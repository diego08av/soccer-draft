"""Import user-supplied XLSX values without executing formulas or workbook instructions."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
from zipfile import ZipFile
import xml.etree.ElementTree as ET

NS = {'m': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
VERSION = 'spreadsheet-170-v1'


def read_players(path):
    result, ids, names = [], set(), set()
    with ZipFile(path) as book:
        strings = [''.join(node.itertext()) for node in ET.fromstring(book.read('xl/sharedStrings.xml')).findall('m:si', NS)] if 'xl/sharedStrings.xml' in book.namelist() else []
        for filename, group in [('xl/worksheets/sheet1.xml', 'Mundial'), ('xl/worksheets/sheet2.xml', 'Brasileirão')]:
            rows = ET.fromstring(book.read(filename)).findall('m:sheetData/m:row', NS)
            for row in rows[1:]:
                cells = {}
                for cell in row.findall('m:c', NS):
                    if cell.find('m:f', NS) is not None:
                        raise ValueError('Fórmulas não são aceitas nas linhas do catálogo.')
                    key = ''.join(c for c in cell.get('r', '') if c.isalpha())
                    value = cell.find('m:v', NS)
                    raw = value.text if value is not None else ''
                    cells[key] = strings[int(raw)] if cell.get('t') == 's' else ''.join(cell.itertext()) if cell.get('t') == 'inlineStr' else raw
                pid, name, position = (cells.get(k, '').strip() for k in ('A', 'B', 'D'))
                if not pid or not name or position not in ('GK', 'DEF', 'MID', 'FWD') or pid in ids or name.casefold() in names:
                    raise ValueError('ID, nome ou posição inválida/duplicada.')
                overall = int(cells['F'])
                if not 0 <= overall <= 99:
                    raise ValueError('Overall deve estar entre 0 e 99.')
                ids.add(pid); names.add(name.casefold())
                result.append(dict(id=pid, name=name, position=position, overall=overall,
                                   nationality='Não informada', club=cells.get('E', '').strip() or 'Não informado',
                                   attributes={k: None for k in ['finishing', 'passing', 'dribbling', 'pace', 'defending', 'physical', 'positioning', 'stamina', 'reflexes', 'aerial']},
                                   rating_mode='overall_only', catalog_version=VERSION, group=group,
                                   source='Planilha fornecida pelo proprietário do Football Draft',
                                   provided_source=cells.get('N', ''), provided_rating_type=cells.get('M', ''), notes=cells.get('O', ''),
                                   ratings_source='Overall fornecido pelo proprietário; sem verificação independente',
                                   ratings_edition='Planilha 170 jogadores · 31/10/2026',
                                   ratings_license='Origem externa declarada na planilha; licença não verificada',
                                   updated_at='2026-10-31', affiliation_as_of=None, market_value=None,
                                   image_path='/placeholder.svg', image_license='Arte original do projeto — CC0', fictional=False))
    if len(result) != 170:
        raise ValueError(f'Esperados 170 registros; encontrados {len(result)}.')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('workbook', type=Path)
    parser.add_argument('--output', type=Path, default=Path(__file__).resolve().parents[1] / 'data/players.json')
    args = parser.parse_args()
    players = read_players(args.workbook)
    if args.output.exists():
        archive = args.output.parent / 'archives/players-legacy-v1.json'
        archive.parent.mkdir(exist_ok=True)
        if not archive.exists():
            shutil.copy2(args.output, archive)
    args.output.write_text(json.dumps(players, ensure_ascii=False, indent=2), encoding='utf-8')
    metadata = dict(file=args.workbook.name, sha256=hashlib.sha256(args.workbook.read_bytes()).hexdigest(),
                    count=len(players), positions=dict(Counter(p['position'] for p in players)),
                    imported_at=datetime.now(timezone.utc).isoformat(), rating_mode='overall_only')
    args.output.with_name('catalog_import.json').write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding='utf-8')
    print('Importados 170 jogadores; atributos individuais não inventados.')
