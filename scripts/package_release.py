"""Create a source archive for deployment using an explicit allowlist.

Never include SQLite rooms/tokens, local tools, credentials or backups.
"""
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
FILES = ['Dockerfile', '.dockerignore', '.gitignore', 'render.yaml', 'README.md', 'ARQUITETURA_SIMULACAO.md', 'FOTOS.md',
         'PUBLICAR.md', 'ADMINISTRACAO.md', 'SOURCES.md', 'VALIDATION.md', 'backend/requirements.txt',
         'backend/requirements.lock.txt', 'backend/pytest.ini', 'frontend/package.json',
         'frontend/package-lock.json', 'frontend/tsconfig.json', 'frontend/vite.config.ts',
         'frontend/index.html', 'scripts/package_release.py', 'preencher_fotos.py', 'requirements-fotos.txt']
DIRECTORIES = ['backend/app', 'backend/data', 'backend/scripts', 'backend/tests',
               'frontend/src', 'frontend/public', 'frontend/tests']
EXTENSIONS = {'.py', '.json', '.tsx', '.ts', '.mjs', '.css', '.svg', '.png', '.jpg', '.jpeg', '.webp'}


def source_files():
    result = {ROOT / p for p in FILES}
    for directory in DIRECTORIES:
        result.update(p for p in (ROOT / directory).rglob('*')
                      if p.is_file() and not p.is_symlink() and p.suffix in EXTENSIONS
                      and p.name != 'admin-auth.json'
                      and not any(part.startswith('.') or part == '__pycache__' for part in p.relative_to(ROOT).parts))
    for path in sorted(result):
        if not path.resolve().is_relative_to(ROOT) or not path.is_file():
            raise ValueError(f'Arquivo inválido ou ausente: {path.name}')
        yield path


if __name__ == '__main__':
    output = ROOT / 'release/football-draft-publicacao.zip'
    output.parent.mkdir(exist_ok=True)
    with ZipFile(output, 'w', compression=ZIP_DEFLATED) as archive:
        for path in source_files():
            archive.write(path, path.relative_to(ROOT).as_posix())
    print(f'Pacote criado: {output}')
