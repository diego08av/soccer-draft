"""Resumable owner photo import. Local originals and the input workbook stay intact."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import sys
import time
import unicodedata
from urllib.parse import quote, urlparse

ROOT = Path(__file__).resolve().parents[2]
MAX_BYTES = 12_000_000


class RemoteBlocked(RuntimeError):
    pass


def read_json(path, default):
    return json.loads(path.read_text(encoding='utf-8-sig')) if path.exists() else default


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
    temporary.replace(path)


def norm(value):
    text = unicodedata.normalize('NFKD', str(value or ''))
    return re.sub(r'[^a-z0-9]+', ' ', ''.join(c for c in text if not unicodedata.combining(c)).lower()).strip()


def plain(value):
    from html import unescape
    return unescape(re.sub(r'<[^>]*>', '', str(value or ''))).strip()[:2000]


def api(session, url, params):
    response = session.get(url, params=params, timeout=20)
    if response.status_code in (403, 429):
        raise RemoteBlocked(f'HTTP {response.status_code}: busca interrompida, cache preservado.')
    response.raise_for_status()
    return response.json()


def find_photo(session, name, position=None):
    for language in ('en', 'pt'):
        root = f'https://{language}.wikipedia.org/w/api.php'
        hits = api(session, root, dict(action='query', list='search', srsearch=f'intitle:"{name}" footballer', srlimit=5, format='json'))
        for hit in hits.get('query', {}).get('search', []):
            title = hit['title'];a, b = norm(name), norm(hit['title'])
            if not (a == b or b.startswith(a+' ') or a.startswith(b+' ')):
                continue
            result = api(session, root, dict(action='query', prop='pageimages|extracts', piprop='thumbnail|name',
                pithumbsize=480, exintro=1, explaintext=1, titles=title, format='json'))
            for page in result.get('query', {}).get('pages', {}).values():
                intro=norm(page.get('extract',''))
                if not any(word in intro for word in ('football','futebol','soccer','goalkeeper')):
                    continue
                born=re.search(r'(?:born|nascido|nasceu)[^.;()]{0,70}?\b(19\d\d|20\d\d)\b',intro)
                if not born or not 1980<=int(born[1])<=2010:continue
                keeper=any(word in intro for word in ('goalkeeper','goleiro'))
                if position and (position=='GK')!=keeper:continue
                url, filename = page.get('thumbnail',{}).get('source'), page.get('pageimage')
                if not url or not filename or urlparse(url).hostname != 'upload.wikimedia.org':
                    continue
                if re.search(r'logo|crest|badge|flag|coat.of.arms|escudo|emblem',filename,re.I):continue
                metadata = dict(download_url=url, source=f'https://{language}.wikipedia.org/wiki/'+quote(title.replace(' ','_')),
                                commons_file=filename, author='', license='', license_url='', credit_status='pending')
                info = api(session, 'https://commons.wikimedia.org/w/api.php', dict(action='query',
                    titles='File:'+filename, prop='imageinfo', iiprop='extmetadata', format='json'))
                for item in info.get('query',{}).get('pages',{}).values():
                    details = (item.get('imageinfo') or [{}])[0].get('extmetadata',{})
                    metadata.update(author=plain(details.get('Artist',{}).get('value')),
                        license=plain(details.get('LicenseShortName',{}).get('value')),
                        license_url=plain(details.get('LicenseUrl',{}).get('value')))
                    if metadata['author'] and metadata['license'] and metadata['license_url'].startswith('https://'):
                        metadata.update(credit_status='metadata_present', source='https://commons.wikimedia.org/wiki/File:'+quote(filename.replace(' ','_')))
                return metadata
    return None


def download_photo(session, metadata, target):
    from PIL import Image
    response = session.get(metadata['download_url'],timeout=25,stream=True)
    if response.status_code in (403,429):
        raise RemoteBlocked(f'HTTP {response.status_code} no download; sem novas tentativas.')
    response.raise_for_status()
    if not response.headers.get('Content-Type','').startswith('image/'):
        raise ValueError('A resposta não é uma imagem.')
    data = bytearray()
    for chunk in response.iter_content(65536):
        data.extend(chunk)
        if len(data)>MAX_BYTES:raise ValueError('Imagem maior que 12 MB.')
    with Image.open(io.BytesIO(data)) as picture:
        if picture.width*picture.height>20_000_000:raise ValueError('Dimensões excessivas.')
        picture=picture.convert('RGB');picture.thumbnail((480,480))
        temporary=target.with_suffix('.tmp');picture.save(temporary,format='PNG');temporary.replace(target)


def recover_workbook_sources(root):
    """Recover links written by the previous script, without claiming missing credits."""
    source=root/'football_draft_com_fotos.xlsx'
    if not source.exists():return
    from openpyxl import load_workbook
    from zipfile import BadZipFile
    cache=root/'fotos_jogadores';metadata=read_json(cache/'manifest.json',{})
    try:
        workbook=load_workbook(source,read_only=True,data_only=True)
        for sheet in workbook:
            rows=sheet.iter_rows(values_only=True);headers=next(rows,())
            columns={norm(value):i for i,value in enumerate(headers) if value}
            if 'url foto' not in columns or 'fonte da foto' not in columns:continue
            for row in rows:
                pid=str(row[0] or '')
                if not re.fullmatch(r'[A-Za-z0-9_-]+',pid) or metadata.get(pid,{}).get('cache_path','').startswith('verified/'):continue
                image=cache/(pid+'.png')
                url=row[columns['url foto']];origin=row[columns['fonte da foto']]
                if not image.is_file() or not isinstance(url,str) or not isinstance(origin,str):continue
                if urlparse(url).hostname!='upload.wikimedia.org' or urlparse(origin).hostname not in ('en.wikipedia.org','pt.wikipedia.org'):continue
                metadata[pid]=dict(source=origin,download_url=url,author='',license='',license_url='',credit_status='pending',
                    cache_path=pid+'.png',cache_sha256=hashlib.sha256(image.read_bytes()).hexdigest(),identity_status='owner_workbook_unreviewed')
        workbook.close();write_json(cache/'manifest.json',metadata)
    except (OSError,BadZipFile,ValueError):
        # Another owner process may still be saving the workbook; retry next run.
        return


def integrate_local(root=ROOT):
    from PIL import Image
    catalog=read_json(root/'backend/data/players.json',[])
    recover_workbook_sources(root)
    cache=root/'fotos_jogadores';metadata=read_json(cache/'manifest.json',{})
    overrides=read_json(root/'backend/data/photo_overrides.json',{})
    manifest_path=root/'backend/data/photos.json';media=read_json(manifest_path,{})
    output=root/'frontend/public/players';output.mkdir(parents=True,exist_ok=True)
    rows=[]
    for player in catalog:
        pid=player['id']
        if not re.fullmatch(r'[A-Za-z0-9_-]+',pid):raise ValueError('ID inválido para caminho de foto.')
        source=next((cache/(pid+ext) for ext in ('.png','.jpg','.jpeg','.webp') if (cache/(pid+ext)).is_file()),None)
        meta={}
        record=metadata.get(pid,{})
        if record.get('cache_path'):
            candidate=cache/record['cache_path']
            if candidate.resolve().is_relative_to(cache.resolve()) and candidate.is_file() and not candidate.is_symlink() and hashlib.sha256(candidate.read_bytes()).hexdigest()==record.get('cache_sha256'):
                source,meta=candidate,record
        if overrides.get(pid,{}).get('reject_original') and not (meta and meta.get('cache_path','').startswith('verified/')):
            source=None
            if pid in media:media[pid]['available']=False
            (output/(pid+'.webp')).unlink(missing_ok=True)
        error=None
        if source:
            try:
                if source.is_symlink() or source.stat().st_size>MAX_BYTES:raise ValueError('Arquivo inválido ou muito grande.')
                with Image.open(source) as image:
                    if image.width*image.height>20_000_000:raise ValueError('Dimensões excessivas.')
                    image.load();picture=image.convert('RGB');picture.thumbnail((480,480))
                    target=output/(pid+'.webp');picture.save(target,format='WEBP',quality=88,method=4)
                media[pid]=dict(meta,player_name=player['name'],available=True,local_path='/players/'+pid+'.webp',
                    source=meta.get('source',''),author=meta.get('author') or 'Autor não informado',
                    license=meta.get('license') or 'Licença não informada',license_url=meta.get('license_url',''),
                    credit_status=meta.get('credit_status','pending'),provenance='Arquivo local fornecido pelo administrador',
                    changes='Miniatura convertida para WebP; enquadramento por CSS.',sha256=hashlib.sha256(target.read_bytes()).hexdigest())
            except (OSError,ValueError) as exc:error=str(exc)
        photo=media.get(pid,{});relative=photo.get('local_path','')
        actual=root/'frontend/public'/relative.lstrip('/')
        available=bool(photo.get('available') and relative.startswith('/players/') and
            actual.resolve().is_relative_to(output.resolve()) and actual.is_file())
        if pid in media:media[pid]['available']=available
        rows.append(dict(id=pid,name=player['name'],available=available,credit_status=photo.get('credit_status','missing'),error=error))
    known={p['id'] for p in catalog};media={pid:p for pid,p in media.items() if pid in known}
    write_json(manifest_path,media)
    report=dict(total=len(catalog),available=sum(p['available'] for p in rows),missing=sum(not p['available'] for p in rows),
                pending_credits=sum(p['available'] and p['credit_status']=='pending' for p in rows),players=rows)
    write_json(root/'backend/data/photos_report.json',report)
    return report


def export_excel(root=ROOT):
    from openpyxl import load_workbook
    from openpyxl.drawing.image import Image
    source=root/'football_draft_170_jogadores.xlsx'
    if not source.exists():return None
    workbook=load_workbook(source);media=read_json(root/'backend/data/photos.json',{})
    for sheet in workbook:
        if sheet.title=='LEIA-ME':continue
        start=sheet.max_column+1
        for i,title in enumerate(('Foto do site','Arquivo local','Fonte da foto','Autor','Licença','Status foto')):sheet.cell(1,start+i,title)
        for row in range(2,sheet.max_row+1):
            pid=str(sheet.cell(row,1).value or '');photo=media.get(pid,{})
            local=root/'fotos_jogadores'/photo.get('cache_path',pid+'.png')
            if photo.get('available') and local.resolve().is_relative_to((root/'fotos_jogadores').resolve()) and local.is_file() and not local.is_symlink():
                image=Image(str(local));image.width=90;image.height=90
                sheet.add_image(image,sheet.cell(row,start).coordinate);sheet.row_dimensions[row].height=72
            status='Créditos pendentes' if photo.get('credit_status')=='pending' else 'Disponível' if photo.get('available') else 'Sem foto'
            for offset,value in enumerate((photo.get('local_path',''),photo.get('source',''),photo.get('author',''),photo.get('license',''),status),1):
                if value.startswith(('=','+','-','@')):value="'"+value
                sheet.cell(row,start+offset,value)
    destination=root/'football_draft_com_fotos_atualizado.xlsx';workbook.save(destination);return destination


def main(argv=None):
    if hasattr(sys.stdout,'reconfigure'):sys.stdout.reconfigure(encoding='utf-8')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--somente-locais',action='store_true');parser.add_argument('--sem-excel',action='store_true')
    parser.add_argument('--limite',type=int,default=170);args=parser.parse_args(argv)
    catalog=read_json(ROOT/'backend/data/players.json',[]);cache=ROOT/'fotos_jogadores';cache.mkdir(exist_ok=True)
    metadata=read_json(cache/'manifest.json',{})
    if not args.somente_locais:
        import requests
        session=requests.Session();session.headers['User-Agent']='FootballDraft/0.5 (+https://github.com/diego08av/football-draft; photo importer)'
        for player in catalog[:max(0,args.limite)]:
            pid=player['id'];target=cache/'verified'/(pid+'.png');target.parent.mkdir(exist_ok=True)
            record=metadata.get(pid,{})
            if target.exists() and record.get('credit_status')=='metadata_present' and record.get('cache_sha256')==hashlib.sha256(target.read_bytes()).hexdigest():continue
            try:
                found=find_photo(session,player['name'],player['position'])
                if found:
                    download_photo(session,found,target)
                    found.update(cache_path='verified/'+pid+'.png',cache_sha256=hashlib.sha256(target.read_bytes()).hexdigest())
                    metadata[pid]=found;write_json(cache/'manifest.json',metadata)
                print(f'{pid}: '+('foto localizada' if found else 'sem correspondência segura'),flush=True)
            except RemoteBlocked as exc:
                print(str(exc),flush=True);break
            except (requests.RequestException,ValueError,OSError) as exc:print(f'{pid}: {exc}',flush=True)
            time.sleep(.5)
    report=integrate_local();destination=None if args.sem_excel else export_excel()
    print(f"Site atualizado: {report['available']}/{report['total']} fotos; {report['missing']} ausentes; {report['pending_credits']} com créditos pendentes.")
    if destination:print(f'Excel atualizado: {destination}')


if __name__=='__main__':main()
