from copy import deepcopy
from collections import Counter
import json
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from app.game import Game
from app.storage import Storage
from app.main import create_app
from app.admin import password_hash
from app.simulation.engine import simulate_match, summarize
from app.simulation.pitch import project_pitch

DATA = Path(__file__).resolve().parents[1] / 'data'


def teams_from_catalog():
    players = json.loads((DATA/'players.json').read_text(encoding='utf-8'))
    pools = {pos:[p for p in players if p['position']==pos] for pos in ['GK','DEF','MID','FWD']}
    return [dict(id=tid,name=tid,tactic='balanced',players=deepcopy([pools['GK'][i],pools['DEF'][i],pools['MID'][i],*pools['FWD'][2*i:2*i+2]])) for i,tid in enumerate(['a','b'])]


def test_exact_single_workbook_catalog():
    players=json.loads((DATA/'players.json').read_text(encoding='utf-8'))
    assert len(players)==len({p['id'] for p in players})==170
    assert Counter(p['group'] for p in players)=={'Mundial':120,'Brasileirão':50}
    assert Counter(p['position'] for p in players)=={'GK':40,'DEF':45,'MID':40,'FWD':45}
    assert all(0<=p['overall']<=99 and all(v is None for v in p['attributes'].values()) for p in players)
    assert players[0]['id']=='M001' and players[0]['overall']==90
    assert next(p for p in players if p['id']=='B001')['overall']==82


@pytest.mark.parametrize('people',[2,3,4])
@pytest.mark.parametrize('mode,prefix,count',[('world','M',120),('brazil','B',50),('all','',170)])
def test_mode_limits_all_auction_and_free_signings(tmp_path,people,mode,prefix,count):
    store=Storage(tmp_path/'modes.db'); now=[1000.]
    try:
        game=Game(store,clock=lambda:now[0])
        room,host=game.join('Owner',catalog_mode=mode)
        game.configure(room,host,{'participants':people,'cards_per_round':2 if people==2 else 4})
        for i in range(people-1):game.join(f'Guest {i}',room['code'])
        for member in room['members']:member['connected']=True
        game.action(room,host,'start')
        assert len(room['draft_catalog'])==count
        while room['phase']=='auction':
            assert room['auction']['player']['id'].startswith(prefix)
            now[0]=room['auction']['deadline'];game.tick(room)
        signings=[s['player'] for m in room['members'] for s in m['team']]
        assert all(p['id'].startswith(prefix) for p in signings)
        assert len(signings)==len({p['id'] for p in signings})==5*(2 if people==2 else 4)
        assert all(not p.get('fictional') for p in signings)
    finally:store.close()


def test_registered_attributes_affect_simulation_and_missing_values_are_estimated():
    teams=teams_from_catalog()
    original=simulate_match(*teams,seed=812)
    for team in teams:
        for p in team['players']:p['attributes']={k:99 for k in p['attributes']}
    changed=simulate_match(*teams,seed=812)
    assert original['frames']!=changed['frames']
    assert all(p['simulation_profile']['sources']['passing']=='registered' for t in changed['teams'] for p in t['players'])
    for team in teams:
        for p in team['players']:p.pop('attributes')
    assert simulate_match(*teams,seed=812)['events']==original['events']


def test_pitch_projection_reproducible_and_does_not_change_stats():
    result=simulate_match(*teams_from_catalog(),seed=7)
    original=deepcopy(result['events'])
    frames=project_pitch(result['teams'],deepcopy(original))
    assert frames==project_pitch(result['teams'],deepcopy(original))
    assert summarize(frames,result['teams'])==result['stats']
    assert [{k:v for k,v in e.items() if k!='pitch'} for e in frames]==original
    for event in frames:
        pitch=event['pitch']
        assert 0<=pitch['ball'][0]<=100 and 0<=pitch['ball'][1]<=64
        assert all(0<=xy[0]<=100 and 0<=xy[1]<=64 for xy in pitch['actors'].values())
        if event['type']=='goal':assert pitch['ball'][0] in (0,100) and pitch['ball'][1]==32
        if event['period']=='second_half':assert pitch['flipped']


def test_old_overrides_remain_stored_but_not_in_new_catalog(tmp_path):
    store=Storage(tmp_path/'archive.db')
    try:
        legacy=json.loads((DATA/'archives/players-legacy-v1.json').read_text(encoding='utf-8'))[0]
        store.save_player(legacy,None,'test')
        game=Game(store)
        assert len(game.catalog)==170 and all(p['id']!='p001' for p in game.catalog)
        assert store.connection.execute('SELECT count(*) FROM catalog_overrides').fetchone()[0]==1
    finally:store.close()


def test_overall_only_admin_can_add_goalkeeper_with_group(tmp_path):
    secret='owner-test-secret'
    with TestClient(create_app(tmp_path/'owner.db',admin_hash=password_hash(secret))) as client:
        headers={'X-Draft-Admin':'1'}
        assert client.post('/api/admin/login',json={'password':secret},headers=headers).status_code==200
        response=client.post('/api/admin/players',headers=headers,json=dict(name='Novo GK',club='Clube',nationality='Brasil',position='GK',overall=82,group='Brasileirão'))
        assert response.status_code==201
        assert response.json()['group']=='Brasileirão' and response.json()['rating_mode']=='overall_only'
        assert response.json()['attributes']=={}


def test_create_api_accepts_mode_and_rejects_unknown(tmp_path):
    with TestClient(create_app(tmp_path/'api-mode.db')) as client:
        assert client.post('/api/rooms',json={'name':'Host','catalog_mode':'unknown'}).status_code==422
        identity=client.post('/api/rooms',json={'name':'Host','catalog_mode':'brazil'}).json()
        with client.websocket_connect('/ws/'+identity['code']) as ws:
            ws.send_json({'token':identity['token']})
            assert ws.receive_json()['room']['settings']['catalog_mode']=='brazil'
