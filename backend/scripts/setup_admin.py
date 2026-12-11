"""Owner-only terminal setup: never set the password through a public web form."""
import argparse
import getpass
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.admin import password_hash


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Configurar a senha privada do administrador.')
    parser.add_argument('--output', type=Path, help='Arquivo de configuração privado; não publique este arquivo.')
    parser.add_argument('--replace', action='store_true', help='Trocar uma senha já configurada; reinicie o backend para invalidar sessões.')
    args = parser.parse_args()
    database = Path(os.getenv('DRAFT_DB', str(Path(__file__).resolve().parents[1] / 'draft.db')))
    target = args.output or Path(os.getenv('DRAFT_ADMIN_CONFIG', str(database.with_name('admin-auth.json'))))
    if target.exists() and not args.replace:
        raise SystemExit('Já há uma senha configurada. Use --replace para trocá-la.')
    password = getpass.getpass('Crie sua senha de administrador (mínimo 12 caracteres): ')
    if not 12 <= len(password) <= 256:
        raise SystemExit('Use entre 12 e 256 caracteres.')
    if password != getpass.getpass('Repita sua senha: '):
        raise SystemExit('As senhas não coincidem. Nada foi alterado.')
    target.parent.mkdir(parents=True, exist_ok=True)
    contents = json.dumps({'password_hash': password_hash(password)}, indent=2)
    # Newly-created files are private on POSIX. Windows inherits the owner's folder ACL.
    descriptor = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, 'w', encoding='utf-8') as file:
        file.write(contents)
    print(f'Configuração privada salva em {target.resolve()}')
    print('Reinicie o backend e abra Administração no rodapé do jogo.')
