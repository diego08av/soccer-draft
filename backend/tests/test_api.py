from concurrent.futures import ThreadPoolExecutor
from fastapi.testclient import TestClient
from app.main import create_app


def test_tournament_preparation_process_keeps_health_responsive(tmp_path):
    from time import perf_counter
    from test_workbook_catalog_pitch import teams_from_catalog
    app = create_app(tmp_path/'preparation.db')
    with TestClient(app) as client:
        host = client.post('/api/rooms', json={'name': 'Host'}).json()
        code = host['code']
        client.post(f'/api/rooms/{code}/join', json={'name': 'Guest'})
        room = app.state.game.rooms[code]
        for member, team in zip(room['members'], teams_from_catalog()):
            member['team'] = [dict(player=p, price=0) for p in team['players']]
        room['phase'] = 'teams'
        with client.websocket_connect(f'/ws/{code}') as ws:
            ws.send_json({'token': host['token']})
            ws.receive_json()
            # Editing a tactic after prewarming must invalidate the old result.
            ws.send_json({'type': 'tactic', 'value': 'defensive'})
            ws.receive_json()
            ws.send_json({'type': 'start_tournament'})
            start = perf_counter()
            assert client.get('/api/health').status_code == 200
            assert perf_counter()-start < 2
            state = ws.receive_json()
            assert state['type'] == 'state'
            assert state['room']['phase'] == 'tournament'
            assert state['room']['tournament']['matches'][0]['teams'][0]['tactic'] == 'defensive'


def test_simultaneous_passes_close_once_and_sync_next_card(tmp_path):
    app=create_app(tmp_path/'simultaneous-passes.db')
    with TestClient(app) as client:
        host=client.post('/api/rooms',json={'name':'Host'}).json();code=host['code']
        guest=client.post(f'/api/rooms/{code}/join',json={'name':'Guest'}).json()
        with client.websocket_connect(f'/ws/{code}') as a,client.websocket_connect(f'/ws/{code}') as b:
            a.send_json({'token':host['token']});a.receive_json()
            b.send_json({'token':guest['token']});b.receive_json();a.receive_json()
            a.send_json({'type':'settings','settings':{'participants':2,'cards_per_round':2}})
            a.receive_json();b.receive_json()
            a.send_json({'type':'start'})
            old=a.receive_json()['room']['auction']['id'];b.receive_json()
            with ThreadPoolExecutor(2) as pool:
                list(pool.map(lambda ws:ws.send_json({'type':'pass','auction_id':old}),[a,b]))
            states_a=[a.receive_json()['room'] for _ in range(2)]
            states_b=[b.receive_json()['room'] for _ in range(2)]
            assert states_a[-1]['auction']['id']==states_b[-1]['auction']['id']!=old
            assert len(states_a[-1]['history'])==1
            assert states_a[-1]['history'][0]['winner'] is None
            a.send_json({'type':'bid','auction_id':old,'amount':1})
            assert a.receive_json()['type']=='error'
            a.receive_json();b.receive_json()
            assert len(app.state.game.rooms[code]['history'])==1


def test_room_api_and_websocket_reconnection(tmp_path):
    with TestClient(create_app(tmp_path / 'api.db')) as client:
        assert client.get('/api/health').status_code == 200
        host = client.post('/api/rooms', json={'name': 'Host'}).json()
        code = host['code']
        assert client.post(f'/api/rooms/{code}/join', json={'name': 'Host'}).status_code == 400
        assert client.post('/api/rooms/XXXXXX/join', json={'name': 'Other'}).status_code == 400
        for i in range(3):
            assert client.post(f'/api/rooms/{code}/join', json={'name': f'Guest{i}'}).status_code == 200
        assert client.post(f'/api/rooms/{code}/join', json={'name': 'Fifth'}).status_code == 400
        with client.websocket_connect(f'/ws/{code}') as ws:
            ws.send_json({'token': host['token']})
            room = ws.receive_json()['room']
            assert room['members'][0]['connected']
            assert 'token' not in str(room)
            ws.send_json({'type': 'start'})
            assert ws.receive_json()['type'] == 'error'
            ws.receive_json()
        with client.websocket_connect(f'/ws/{code}') as ws:
            ws.send_json({'token': host['token']})
            room = ws.receive_json()['room']
            assert room['members'][0]['id'] == host['member_id']
            assert room['members'][0]['coins'] == 50


def test_settings_are_synchronized_and_results_cannot_be_forged(tmp_path):
    app = create_app(tmp_path / 'protocol.db')
    with TestClient(app) as client:
        host = client.post('/api/rooms', json={'name': 'Host'}).json()
        code = host['code']
        guest = client.post(f'/api/rooms/{code}/join', json={'name': 'Guest'}).json()
        with client.websocket_connect(f'/ws/{code}') as a, client.websocket_connect(f'/ws/{code}') as b:
            a.send_json({'token': host['token']}); a.receive_json()
            b.send_json({'token': guest['token']}); b.receive_json(); a.receive_json()
            a.send_json({'type': 'settings', 'settings': {'starting_coins': 75, 'minimum_bid': 5}})
            state_a, state_b = a.receive_json()['room'], b.receive_json()['room']
            assert state_a['settings'] == state_b['settings']
            assert all(m['coins'] == 75 for m in state_b['members'])
            b.send_json({'type': 'settings', 'settings': {'starting_coins': 100}})
            assert b.receive_json()['type'] == 'error'
            b.receive_json(); a.receive_json()
            b.send_json({'type': 'set_result', 'winner_id': guest['member_id'], 'coins': 999})
            assert b.receive_json()['type'] == 'error'
            state_b = b.receive_json()['room']; a.receive_json()
            assert state_b['tournament'] is None
            assert all(m['coins'] == 75 for m in state_b['members'])
            a.send_json({'type': ['bad']})
            assert a.receive_json()['type'] == 'error'
            a.receive_json(); b.receive_json()


def test_simultaneous_bids_are_serialized(tmp_path):
    with TestClient(create_app(tmp_path / 'concurrent.db')) as client:
        identities = [client.post('/api/rooms', json={'name': 'Host'}).json()]
        code = identities[0]['code']
        identities += [client.post(f'/api/rooms/{code}/join', json={'name': f'Guest{i}'}).json() for i in range(3)]
        from contextlib import ExitStack
        with ExitStack() as stack:
            sockets = []
            for identity in identities:
                ws = stack.enter_context(client.websocket_connect(f'/ws/{code}'))
                ws.send_json({'token': identity['token']})
                ws.receive_json()
                # Each new connection broadcasts to existing sockets.
                for prior in sockets:
                    prior.receive_json()
                sockets.append(ws)
            sockets[0].send_json({'type': 'start'})
            states = [ws.receive_json()['room'] for ws in sockets]
            auction_id = states[0]['auction']['id']
            with ThreadPoolExecutor(2) as pool:
                list(pool.map(lambda ws: ws.send_json({'type': 'bid', 'auction_id': auction_id, 'amount': 10}), sockets[:2]))
            # Observer receives one broadcast per action; exactly one bid can win.
            states = [sockets[2].receive_json()['room'] for _ in range(2)]
            assert states[-1]['auction']['bid'] == 10
            assert states[0]['auction']['leader'] == states[1]['auction']['leader']
            assert all(m['coins'] == 50 for m in states[-1]['members'])
