"""Download only explicitly reviewed public assets; use local files as cache.

No search, scraping, authentication, retry loops or bypass of HTTP restrictions.
"""
import hashlib
import json
from pathlib import Path
import sys
import httpx

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / 'backend/data/photos.json'


def download():
    manifest = json.loads(MANIFEST.read_text(encoding='utf-8'))
    overrides_path = MANIFEST.with_name('photo_overrides.json')
    overrides = json.loads(overrides_path.read_text(encoding='utf-8')) if overrides_path.exists() else {}
    failed = []
    with httpx.Client(headers={'User-Agent': 'FootballDraft/0.2 (licensed static asset download)'}, timeout=30) as client:
        for pid, photo in manifest.items():
            if overrides.get(pid,{}).get('reject_original') and not photo.get('cache_path','').startswith('verified/'):
                photo['available']=False
                print(f'{pid}: imagem original rejeitada; aguardando nova fonte')
                continue
            target = ROOT / 'frontend/public' / photo['local_path'].lstrip('/')
            if target.exists() and photo.get('sha256') == hashlib.sha256(target.read_bytes()).hexdigest():
                print(f'{pid}: cache local')
                continue
            try:
                response = client.get(photo['download_url'])
                response.raise_for_status()
                if not response.headers.get('content-type', '').startswith('image/') or len(response.content) > 12_000_000:
                    raise ValueError('Arquivo inválido ou muito grande.')
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(response.content)
                photo.update(available=True, sha256=hashlib.sha256(response.content).hexdigest())
                print(f'{pid}: foto salva')
            except Exception as error:
                print(f'{pid}: falha explícita: {error}')
                photo['available'] = False
                failed.append(pid)
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
    if failed:
        sys.exit(1)


if __name__ == '__main__':
    download()
