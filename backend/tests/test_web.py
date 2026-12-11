from fastapi.testclient import TestClient
import pytest
from app.main import create_app


@pytest.fixture
def site(tmp_path):
    root = tmp_path / 'dist'
    root.mkdir()
    (root / 'index.html').write_text('<html>FOOTBALL DRAFT</html>', encoding='utf-8')
    (root / 'assets').mkdir()
    (root / 'assets/app.js').write_text('console.log("draft")', encoding='utf-8')
    (tmp_path / 'secret.txt').write_text('not public', encoding='utf-8')
    (root / '.env').write_text('not public', encoding='utf-8')
    with TestClient(create_app(tmp_path / 'draft.db', frontend_dir=root)) as client:
        yield client


def test_serves_frontend_and_same_origin_api_and_websocket(site):
    assert 'FOOTBALL DRAFT' in site.get('/').text
    assert site.get('/assets/app.js').status_code == 200
    assert 'javascript' in site.get('/assets/app.js').headers['content-type']
    identity = site.post('/api/rooms', json={'name': 'Online'}).json()
    with site.websocket_connect('/ws/' + identity['code']) as ws:
        ws.send_json({'token': identity['token']})
        assert ws.receive_json()['room']['members'][0]['name'] == 'Online'


@pytest.mark.parametrize('path', ['/api/unknown', '/ws/unknown', '/assets/missing.js', '/.env', '/%2e%2e/secret.txt', '/backend/draft.db'])
def test_unknown_routes_and_private_files_are_not_served(site, path):
    assert site.get(path).status_code == 404


def test_invalid_build_fails_explicitly(tmp_path):
    with pytest.raises(RuntimeError, match='Build do frontend'):
        create_app(tmp_path / 'test.db', frontend_dir=tmp_path / 'missing')
