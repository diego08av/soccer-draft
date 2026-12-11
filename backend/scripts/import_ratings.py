"""Offline, explicit import; no proprietary API or scraping."""
import argparse
import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.catalog import merge_ratings

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Importar arquivo de ratings com direitos de uso documentados.')
    parser.add_argument('updates', type=Path)
    parser.add_argument('--catalog', type=Path, default=Path(__file__).resolve().parents[1] / 'data/players.json')
    parser.add_argument('--replace', action='store_true', help='Substituir somente as notas explicitamente presentes no arquivo.')
    args = parser.parse_args()
    original = json.loads(args.catalog.read_text(encoding='utf-8'))
    updates = json.loads(args.updates.read_text(encoding='utf-8'))
    result = merge_ratings(original, updates, args.replace)
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%f')
    shutil.copy2(args.catalog, args.catalog.with_suffix(f'.{stamp}.bak'))
    temporary = args.catalog.with_suffix('.tmp')
    temporary.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    temporary.replace(args.catalog)
    print('Importação concluída com backup. Reinicie o backend; drafts existentes preservam seus ratings.')
