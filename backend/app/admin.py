"""Single-owner catalog administration. No public account registration."""
import hashlib
import json
import logging
import os
import secrets
import time
import unicodedata
from collections import deque
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, StrictInt, field_validator, model_validator
from starlette.concurrency import run_in_threadpool

ITERATIONS = 600_000
COOKIE = 'fd_admin'
SESSION_SECONDS = 8 * 60 * 60
Rating = Annotated[StrictInt, Field(ge=0, le=99)]
log = logging.getLogger('football-draft.admin')


def password_hash(password, salt=None):
    salt = salt or secrets.token_hex(24)
    digest = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), bytes.fromhex(salt), ITERATIONS).hex()
    return f'pbkdf2_sha256${ITERATIONS}${salt}${digest}'


def verify_password(password, encoded):
    try:
        algorithm, iterations, salt, expected = encoded.split('$')
        if algorithm != 'pbkdf2_sha256' or int(iterations) != ITERATIONS:
            return False
        actual = password_hash(password, salt).split('$')[-1]
        return secrets.compare_digest(actual, expected)
    except (ValueError, TypeError):
        return False


class Attributes(BaseModel):
    model_config = ConfigDict(extra='forbid')
    finishing: Rating | None = None
    passing: Rating | None = None
    dribbling: Rating | None = None
    pace: Rating | None = None
    acceleration: Rating | None = None
    defending: Rating | None = None
    physical: Rating | None = None
    positioning: Rating | None = None
    stamina: Rating | None = None
    aerial: Rating | None = None
    reflexes: Rating | None = None
    free_kicks: Rating | None = None
    penalties: Rating | None = None
    corners: Rating | None = None


class PlayerInput(BaseModel):
    model_config = ConfigDict(extra='forbid')
    name: str = Field(min_length=1, max_length=80)
    nationality: str = Field(min_length=1, max_length=60)
    club: str = Field(min_length=1, max_length=80)
    position: Literal['GK', 'DEF', 'MID', 'FWD']
    overall: Rating
    attributes: Attributes | None = None
    fictional: bool = False
    group: Literal['Mundial', 'Brasileirão'] = 'Mundial'
    revision: Annotated[StrictInt, Field(ge=0)] = 0

    @field_validator('name', 'nationality', 'club')
    @classmethod
    def clean_text(cls, value):
        value = value.strip()
        if not value or any(unicodedata.category(c).startswith('C') for c in value):
            raise ValueError('Preencha o texto sem caracteres de controle.')
        return value

    @model_validator(mode='after')
    def goalkeeper(self):
        if self.attributes and self.position != 'GK' and self.attributes.reflexes is not None:
            raise ValueError('Reflexos são exclusivos dos goleiros.')
        return self


class Login(BaseModel):
    model_config = ConfigDict(extra='forbid')
    password: str = Field(min_length=1, max_length=256)


def normalize(value):
    return ''.join(c for c in unicodedata.normalize('NFKD', value.casefold()) if not unicodedata.combining(c)).strip()


class AdminAuth:
    def __init__(self, config_path, encoded=None, clock=time.monotonic):
        self.config_path = Path(config_path)
        self.encoded = encoded or os.getenv('DRAFT_ADMIN_PASSWORD_HASH')
        if not self.encoded and Path(config_path).is_file():
            self.encoded = json.loads(Path(config_path).read_text(encoding='utf-8'))['password_hash']
        if self.encoded:
            try:
                algorithm, iterations, salt, digest = self.encoded.split('$')
                if algorithm != 'pbkdf2_sha256' or iterations != str(ITERATIONS) or len(bytes.fromhex(salt)) != 24 or len(bytes.fromhex(digest)) != 32:
                    raise ValueError()
            except (ValueError, TypeError):
                raise RuntimeError('Configuração de senha administrativa inválida.') from None
        self.clock, self.sessions, self.attempts = clock, {}, {}
        self.global_attempts = deque()

    def enabled(self):
        if not self.encoded and self.config_path.is_file():
            try:
                # Pick up initial terminal setup even if the server was already running.
                self.encoded = AdminAuth(self.config_path).encoded
            except (OSError, ValueError, KeyError, RuntimeError):
                raise HTTPException(503, 'Não foi possível ler a configuração administrativa. Confira o arquivo de senha no servidor.') from None
        if not self.encoded:
            raise HTTPException(503, 'Administração desativada. Configure sua senha no servidor com setup_admin.py.')

    def reserve_attempt(self, address):
        now = self.clock()
        while self.global_attempts and self.global_attempts[0] <= now-60:
            self.global_attempts.popleft()
        self.attempts = {key: [t for t in values if t > now-900] for key, values in self.attempts.items() if any(t > now-900 for t in values)}
        if len(self.global_attempts) >= 30 or len(self.attempts.get(address, [])) >= 5:
            raise HTTPException(429, 'Muitas tentativas. Aguarde antes de tentar novamente.')
        self.global_attempts.append(now)
        self.attempts.setdefault(address, []).append(now)

    def new_session(self):
        now = self.clock()
        self.sessions = {key: deadline for key, deadline in self.sessions.items() if deadline > now}
        # Bounded sessions; a new login can replace the oldest session.
        if len(self.sessions) >= 10:
            del self.sessions[next(iter(self.sessions))]
        token = secrets.token_urlsafe(48)
        self.sessions[hashlib.sha256(token.encode()).hexdigest()] = now + SESSION_SECONDS
        return token

    def require(self, request: Request):
        self.enabled()
        require_header(request)
        token = request.cookies.get(COOKIE, '')
        key = hashlib.sha256(token.encode()).hexdigest()
        if self.sessions.get(key, 0) <= self.clock():
            self.sessions.pop(key, None)
            raise HTTPException(401, 'Entre com sua senha de administrador.')


def require_header(request):
    # Cross-origin form posts cannot set this header; CORS never permits arbitrary origins.
    if request.headers.get('X-Draft-Admin') != '1':
        raise HTTPException(403, 'Requisição administrativa inválida.')
    if request.headers.get('Sec-Fetch-Site') == 'cross-site':
        raise HTTPException(403, 'Use a administração no próprio endereço do jogo.')


def register_admin(app, game, config_path, encoded=None):
    auth = AdminAuth(config_path, encoded)
    app.state.admin_auth = auth
    router = APIRouter(prefix='/api/admin', tags=['admin'])

    @app.middleware('http')
    async def private_responses(request, call_next):
        response = await call_next(request)
        if request.url.path.startswith('/api/admin'):
            response.headers['Cache-Control'] = 'no-store'
        return response

    @router.post('/login')
    async def login(body: Login, request: Request, response: Response):
        auth.enabled()
        require_header(request)
        address = request.client.host if request.client else 'unknown'
        auth.reserve_attempt(address)
        if not await run_in_threadpool(verify_password, body.password, auth.encoded):
            raise HTTPException(401, 'Senha incorreta.')
        auth.attempts.pop(address, None)
        secure = os.getenv('DRAFT_COOKIE_SECURE', '').lower() == 'true' or request.url.scheme == 'https'
        response.set_cookie(COOKIE, auth.new_session(), max_age=SESSION_SECONDS, httponly=True,
                            secure=secure, samesite='strict', path='/api/admin')
        return {'ok': True}

    @router.post('/logout', dependencies=[Depends(auth.require)])
    async def logout(request: Request, response: Response):
        auth.sessions.pop(hashlib.sha256(request.cookies.get(COOKIE, '').encode()).hexdigest(), None)
        response.delete_cookie(COOKIE, path='/api/admin', httponly=True, samesite='strict')
        return {'ok': True}

    @router.get('/players', dependencies=[Depends(auth.require)])
    async def players():
        return {'players': [dict(p, revision=p.get('revision', 0)) for p in game.catalog]}

    def save(body, pid=None):
        old = next((p for p in game.catalog if p['id'] == pid), None)
        if pid and old is None:
            raise HTTPException(404, 'Jogador não encontrado.')
        if body.revision != (old.get('revision', 0) if old else 0):
            raise HTTPException(409, 'Este jogador foi alterado em outra janela. Recarregue o catálogo.')
        for p in game.catalog:
            if p['id'] != pid and normalize(p['name']) == normalize(body.name) and normalize(p['nationality']) == normalize(body.nationality):
                raise HTTPException(409, 'Já existe um jogador com esse nome e nacionalidade.')
        now = datetime.now(timezone.utc).isoformat()
        data = body.model_dump(exclude={'revision'}, exclude_none=True)
        if old and 'group' not in body.model_fields_set:
            data.pop('group', None)
        player = {**deepcopy(old or {}), **data,
                  'id': pid or 'custom_' + secrets.token_hex(12),
                  'revision': (old.get('revision', 0) if old else 0) + 1,
                  'updated_at': now[:10], 'ratings_updated_at': now[:10],
                  'ratings_source': 'Avaliação própria editada pelo administrador do Football Draft',
                  'ratings_edition': 'Football Draft · catálogo personalizado',
                  'ratings_license': 'Avaliações próprias do jogo'}
        player['rating_mode'] = 'overall_only'
        player['catalog_version'] = 'spreadsheet-170-v1'
        player.setdefault('attributes', {})
        if not old:
            player.update(source='Cadastro manual do administrador; dados não verificados externamente',
                          affiliation_as_of=None, market_value=None, image_path='/placeholder.svg',
                          image_license='Arte original do projeto — CC0')
        # The override and audit record commit together, before changing live memory.
        game.storage.save_player(player, old, now)
        game.catalog = [player if p['id'] == pid else p for p in game.catalog] if old else [*game.catalog, player]
        log.info('Catálogo alterado pelo administrador: %s, revisão %s', player['id'], player['revision'])
        return player

    @router.post('/players', dependencies=[Depends(auth.require)], status_code=201)
    async def add_player(body: PlayerInput):
        return save(body)

    @router.put('/players/{pid}', dependencies=[Depends(auth.require)])
    async def edit_player(pid: str, body: PlayerInput):
        return save(body, pid)

    @router.get('/export', dependencies=[Depends(auth.require)])
    async def export():
        # A complete public player catalog; never include room data or auth configuration.
        from fastapi.responses import JSONResponse
        return JSONResponse(game.catalog, headers={'Content-Disposition': 'attachment; filename="football-draft-jogadores.json"'})

    app.include_router(router)
