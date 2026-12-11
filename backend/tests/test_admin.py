from copy import deepcopy
from pathlib import Path
import json
import pytest
from fastapi.testclient import TestClient
from app.admin import password_hash, verify_password
from app.game import Game, RuleError
from app.main import create_app
from app.storage import Storage

PASSWORD = 'owner-only-test-password-2026'
HEADERS = {'X-Draft-Admin': '1'}


@pytest.fixture(scope='module')
def encoded():
    return password_hash(PASSWORD)


@pytest.fixture
def owner(tmp_path, encoded):
    app = create_app(tmp_path / 'admin.db', admin_hash=encoded)
    with TestClient(app) as client:
        yield app, client


def login(client):
    response = client.post('/api/admin/login', json={'password': PASSWORD}, headers=HEADERS)
    assert response.status_code == 200
    return response


def player_input(player):
    return {k: deepcopy(player[k]) for k in ('name', 'nationality', 'club', 'position', 'overall', 'revision')}


def new_player():
    return dict(name='Atleta de Teste', nationality='Brasil', club='Draft FC', position='FWD', overall=85,
                attributes=dict(finishing=87, passing=80, dribbling=82, pace=89, defending=35,
                                physical=80, positioning=86, stamina=82, aerial=72, reflexes=None),
                fictional=True)


def test_auth_disabled_until_owner_configures_password(tmp_path, monkeypatch):
    monkeypatch.delenv('DRAFT_ADMIN_PASSWORD_HASH', raising=False)
    with TestClient(create_app(tmp_path / 'unconfigured.db', admin_config=tmp_path / 'absent.json')) as client:
        assert client.post('/api/admin/login', json={'password': 'anything'}, headers=HEADERS).status_code == 503
        assert client.get('/api/admin/players', headers=HEADERS).status_code == 503


def test_initial_setup_is_detected_without_restarting(tmp_path, monkeypatch, encoded):
    monkeypatch.delenv('DRAFT_ADMIN_PASSWORD_HASH', raising=False)
    config = tmp_path / 'admin-auth.json'
    with TestClient(create_app(tmp_path / 'live.db', admin_config=config)) as client:
        assert client.get('/api/admin/players', headers=HEADERS).status_code == 503
        config.write_text(json.dumps({'password_hash': encoded}), encoding='utf-8')
        assert client.get('/api/admin/players', headers=HEADERS).status_code == 401
        login(client)
        assert client.get('/api/admin/players', headers=HEADERS).status_code == 200


def test_public_users_and_hosts_cannot_administer(owner):
    _, client = owner
    identity = client.post('/api/rooms', json={'name': 'Host'}).json()
    assert client.get('/api/admin/players', headers=HEADERS).status_code == 401
    assert client.post('/api/admin/players', json=new_player(), headers={**HEADERS, 'Authorization': f'Bearer {identity["token"]}'}).status_code == 401
    assert client.put('/api/admin/players/p001', json=new_player(), headers=HEADERS).status_code == 401
    assert client.get('/api/admin/export', headers=HEADERS).status_code == 401
    assert client.post('/api/admin/login', json={'password': PASSWORD}).status_code == 403
    assert client.post('/api/admin/login', json={'password': PASSWORD}, headers={**HEADERS, 'Sec-Fetch-Site': 'cross-site'}).status_code == 403


def test_session_cookie_logout_and_expiry(owner):
    app, client = owner
    response = login(client)
    cookie = response.headers['set-cookie']
    assert 'HttpOnly' in cookie and 'SameSite=strict' in cookie and 'Path=/api/admin' in cookie
    assert 'password' not in response.json() and 'token' not in response.json()
    assert client.get('/api/admin/players', headers=HEADERS).status_code == 200
    assert client.get('/api/admin/players', headers=HEADERS).headers['cache-control'] == 'no-store'
    assert client.post('/api/admin/logout', headers=HEADERS).status_code == 200
    assert client.get('/api/admin/players', headers=HEADERS).status_code == 401
    login(client)
    deadline = max(app.state.admin_auth.sessions.values())
    app.state.admin_auth.clock = lambda: deadline+1
    assert client.get('/api/admin/players', headers=HEADERS).status_code == 401


def test_wrong_password_and_attempt_limit(owner):
    app, client = owner
    for _ in range(5):
        assert client.post('/api/admin/login', json={'password': 'wrong'}, headers=HEADERS).status_code == 401
    assert client.post('/api/admin/login', json={'password': PASSWORD}, headers=HEADERS).status_code == 429
    now = app.state.admin_auth.clock()
    app.state.admin_auth.clock = lambda: now+901
    login(client)


def test_secure_cookie_in_production(owner, monkeypatch):
    _, client = owner
    monkeypatch.setenv('DRAFT_COOKIE_SECURE', 'true')
    assert 'Secure' in login(client).headers['set-cookie']


def test_create_edit_export_and_persistence(owner):
    app, client = owner
    login(client)
    original = (Path(__file__).resolve().parents[1] / 'data/players.json').read_bytes()
    response = client.post('/api/admin/players', json=new_player(), headers=HEADERS)
    assert response.status_code == 201
    added = response.json()
    assert added['id'].startswith('custom_') and added['revision'] == 1
    assert added['market_value'] is None and added['image_path'] == '/placeholder.svg'
    update = player_input(added)
    update['overall'] = 97
    response = client.put('/api/admin/players/' + added['id'], json=update, headers=HEADERS)
    assert response.status_code == 200 and response.json()['revision'] == 2
    assert client.put('/api/admin/players/' + added['id'], json=update, headers=HEADERS).status_code == 409
    exported = client.get('/api/admin/export', headers=HEADERS)
    assert len(exported.json()) == 171
    assert 'attachment' in exported.headers['content-disposition']
    assert not any(key in exported.text for key in ('password_hash', 'fd_admin', 'token'))
    restored = Game(app.state.game.storage)
    assert next(p for p in restored.catalog if p['id'] == added['id'])['overall'] == 97
    assert app.state.game.storage.connection.execute('SELECT count(*) FROM catalog_audit').fetchone()[0] == 2
    assert (Path(__file__).resolve().parents[1] / 'data/players.json').read_bytes() == original


@pytest.mark.parametrize('patch', [{'overall': 100}, {'overall': -1}, {'overall': True}, {'overall': 83.5},
                                  {'name': ' '}, {'position': 'UNKNOWN'}, {'id': 'p001'},
                                  {'image_path': 'https://unauthorized/photo.jpg'},
                                  {'position': 'INVALID'}, {'attributes': {'finishing': 100}}])
def test_invalid_players_never_change_catalog(owner, patch):
    app, client = owner
    login(client)
    assert client.post('/api/admin/players', json={**new_player(), **patch}, headers=HEADERS).status_code == 422
    assert len(app.state.game.catalog) == 170


def test_duplicates_and_unknown_ids(owner):
    _, client = owner
    login(client)
    assert client.post('/api/admin/players', json=new_player(), headers=HEADERS).status_code == 201
    duplicate = {**new_player(), 'name': 'Atléta de Teste'}
    assert client.post('/api/admin/players', json=duplicate, headers=HEADERS).status_code == 409
    assert client.put('/api/admin/players/not-found', json=new_player(), headers=HEADERS).status_code == 404


def test_edit_does_not_change_running_draft(owner):
    app, client = owner
    login(client)
    game = app.state.game
    room, host = game.join('Owner')
    for i in range(3):
        game.join(f'Other {i}', room['code'])
    for member in room['members']:
        member['connected'] = True
    game.start(room, host)
    snapshot = deepcopy(room['draft_catalog'])
    player = next(p for p in client.get('/api/admin/players', headers=HEADERS).json()['players'] if p['id'] == 'M061')
    body = player_input(player)
    body['overall'] = 99
    assert client.put('/api/admin/players/M061', json=body, headers=HEADERS).status_code == 200
    assert room['draft_catalog'] == snapshot
    assert 'draft_catalog' not in game.public(room)
    assert next(p for p in game.catalog if p['id'] == 'M061')['overall'] == 99


def test_password_hash_has_unique_salt_and_checks_secret():
    first, second = password_hash(PASSWORD), password_hash(PASSWORD)
    assert first != second and PASSWORD not in first
    assert verify_password(PASSWORD, first)
    assert not verify_password('wrong', first)
