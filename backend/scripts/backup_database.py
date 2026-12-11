"""Consistent SQLite backup, safe even when the server is running."""
import argparse
import sqlite3
from datetime import datetime, timezone
from pathlib import Path


def backup(source, destination):
    source, destination = Path(source).resolve(), Path(destination).resolve()
    if not source.is_file() or source == destination or destination.exists():
        raise ValueError('Origem inexistente ou destino já existe. Escolha um novo arquivo de backup.')
    destination.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(source.as_uri() + '?mode=ro', uri=True) as original, sqlite3.connect(destination) as copy:
        original.backup(copy)
        if copy.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
            raise RuntimeError('Backup não passou na verificação de integridade.')
    return destination


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--source', type=Path, default=Path(__file__).resolve().parents[1] / 'draft.db')
    parser.add_argument('--destination', type=Path, default=Path(__file__).resolve().parents[2] / 'backups' / f'draft-{datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%f")}.db')
    args = parser.parse_args()
    print(backup(args.source, args.destination))
