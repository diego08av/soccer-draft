import importlib.util
import sqlite3
from pathlib import Path
import pytest


def test_consistent_backup_preserves_source_and_refuses_overwrite(tmp_path):
    script = Path(__file__).resolve().parents[1] / 'scripts/backup_database.py'
    spec = importlib.util.spec_from_file_location('draft_backup', script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    source, target = tmp_path / 'live.db', tmp_path / 'copy.db'
    with sqlite3.connect(source) as db:
        db.execute('CREATE TABLE example (value TEXT)')
        db.execute("INSERT INTO example VALUES ('preserved')")
    module.backup(source, target)
    with sqlite3.connect(target) as db:
        assert db.execute('SELECT value FROM example').fetchone() == ('preserved',)
    with pytest.raises(ValueError):
        module.backup(source, target)
    with pytest.raises(ValueError):
        module.backup(source, source)
