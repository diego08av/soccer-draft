from copy import deepcopy
from math import hypot
import pytest
from app.game import Game, RuleError
from app.storage import Storage
from app.simulation.continuous import ContinuousSimulator, STATES
from app.simulation.engine import simulate_match, summarize
from app.simulation.profiles import profile, set_piece_taker
from app.tournament.service import create_tournament, advance, public_tournament
from app.settings import DEFAULTS
from test_workbook_catalog_pitch import teams_from_catalog


@pytest.fixture
def auction(tmp_path):
    store=Storage(tmp_path/'regressions.db');now=[1000.]
    game=Game(store,clock=lambda:now[0]);room,host=game.join('Owner',catalog_mode='brazil')
    game.configure(room,host,{'participants':2,'cards_per_round':2})
    game.join('Guest',room['code'])
    for member in room['members']:member['connected']=True
    game.action(room,host,'start')
    yield game,room,now
    store.close()


def test_all_pass_closes_immediately_and_stale_close_is_noop(auction):
    game,room,now=auction
    old=deepcopy(room['auction']);now[0]+=2
    for m in room['members']:game.action(room,m,'pass',old['id'])
    assert room['auction']['id']!=old['id']
    assert room['history']==[dict(player_id=old['player']['id'],player=old['player']['name'],winner=None,price=0)]
    assert not game.close_card(room,old['id'])
    with pytest.raises(RuleError):game.action(room,room['members'][0],'bid',old['id'],2)
    now[0]=old['deadline']
    assert not game.tick(room)  # The replaced deadline cannot close the next card.
    assert len(room['history'])==1


def test_passes_award_standing_bid_once_and_preserve_coins(auction):
    game,room,now=auction;host,guest=room['members'];old=deepcopy(room['auction'])
    game.action(room,host,'bid',old['id'],7)
    game.action(room,guest,'pass',old['id'])
    assert host['coins']==43 and host['team'][0]['player']['id']==old['player']['id']
    assert guest['coins']==50 and not game.close_card(room,old['id'])
    assert len(host['team'])==len(room['history'])==1


def test_competing_bids_keep_original_deadline(auction):
    game, room, now = auction
    host, guest = room['members']
    card = room['auction']
    deadline = card['deadline']
    now[0] += 3
    game.action(room, host, 'bid', card['id'], 2)
    now[0] += 3
    game.action(room, guest, 'bid', card['id'], 3)
    assert room['auction']['deadline'] == deadline
    now[0] = deadline
    assert game.tick(room)
    assert guest['team'][0]['player']['id'] == card['player']['id']
    assert guest['coins'] == 47


def test_goal_frequency_guardrail_for_equal_catalog_teams():
    # Distribution check, not a fixed score or a cap imposed on the simulator.
    totals = []
    for seed in range(6):
        result = simulate_match(*teams_from_catalog(), seed, 'balanced')
        totals.append(sum(e['type'] == 'goal' for e in result['events']))
    assert 1 <= sum(totals)/len(totals) <= 5
    assert len(set(totals)) > 1


@pytest.mark.parametrize('people',[2,3,4])
def test_full_position_skips_unshown_cards_immediately(tmp_path,people):
    store=Storage(tmp_path/f'filled-{people}.db')
    try:
        game=Game(store,clock=lambda:1000.)
        room,host=game.join('Owner')
        game.configure(room,host,{'participants':people,'cards_per_round':6})
        for i in range(people-1):game.join(f'Guest{i}',room['code'])
        for m in room['members']:m['connected']=True
        game.action(room,host,'start')
        original_round=room['round']
        for winner in list(room['members']):
            card=room['auction'];game.action(room,winner,'bid',card['id'],1)
            for other in room['members']:
                if other is not winner and not game.filled(other,original_round):
                    game.action(room,other,'pass',card['id'])
        assert room['round']==original_round+1
        assert room['auction']['player']['position']=='DEF'
        assert len(room['history'])==len(room['members'])
        assert all(len(m['team'])==1 and m['coins']==49 for m in room['members'])
    finally:store.close()


def test_playback_deadlines_do_not_accumulate_ticker_jitter():
    current=dict(engine='continuous-2d-v1',minute_seconds=2,finished=False,title='Final',
                 events=[dict(time=100,type='fulltime')])
    cup=dict(matches=[current],current=0,cursor=0,next_at=10.,speed='normal',completed=False)
    for i in range(10):
        advance(cup,DEFAULTS,10+i+.15)
        assert cup['next_at']==11+i
        assert cup['replay_time']==i+1


@pytest.mark.parametrize('people',[2,3,4])
def test_every_exposed_id_unique_even_unsold_and_after_restart(tmp_path,people):
    store=Storage(tmp_path/f'no-repeat-{people}.db');now=[1000.]
    try:
        game=Game(store,clock=lambda:now[0]);room,host=game.join('Owner',catalog_mode='brazil')
        game.configure(room,host,{'participants':people,'cards_per_round':2 if people==2 else 6})
        for i in range(people-1):game.join(f'Guest{i}',room['code'])
        for m in room['members']:m['connected']=True
        game.action(room,host,'start');exposed=[]
        while room['phase']=='auction':
            card=room['auction'];assert card['player']['id'] not in exposed
            exposed.append(card['player']['id'])
            now[0]=card['deadline'];game.tick(room)
            if len(exposed)==3:
                game=Game(store,clock=lambda:now[0]);room=game.room(room['code'])
        recruited=[s['player']['id'] for m in room['members'] for s in m['team']]
        assert not set(exposed)&set(recruited)
        assert len(recruited)==len(set(recruited))==5*(2 if people==2 else 4)
        assert len(room['used'])==len(set(room['used']))
    finally:store.close()


@pytest.fixture(scope='module')
def physical_match():
    return simulate_match(*teams_from_catalog(),seed=8)


def test_continuous_motion_bounds_states_and_goal_causality(physical_match):
    r=physical_match
    assert r['engine']=='continuous-2d-v3' and r['physics_dt']==1/60
    assert r['stats']==summarize(r['events'],r['teams'])
    observed=set()
    for frame in r['frames']:
        assert 0<=frame['ball'][0]<=100 and 0<=frame['ball'][1]<=64
        for a in frame['actors'].values():
            assert .59<=a[0]<=99.41 and .59<=a[1]<=63.41
            assert hypot(a[2],a[3])<=9.5
            assert a[4] in STATES;observed.add(a[4])
    for a,b in zip(r['frames'],r['frames'][1:]):
        dt=b['t']-a['t'];assert abs(dt-.1)<.001
        assert hypot(b['ball'][0]-a['ball'][0],b['ball'][1]-a['ball'][1])<=32*dt+.01
        for pid,p in b['actors'].items():
            if pid in a['actors']:
                old=a['actors'][pid];assert hypot(p[0]-old[0],p[1]-old[1])<=9.5*dt+.01
    assert {'DRIBBLING','SUPPORTING','MARKING','PRESSING','PASSING','SHOOTING'}<=observed
    goals=[e for e in r['events'] if e['type']=='goal'];assert goals
    for goal in goals:
        assert goal['ball'][0] in (0.,100.) and 28.3<=goal['ball'][1]<=35.7
        shot=r['events'][goal['shot_id']]
        assert shot['time']<goal['time'] and shot['player_id']==goal['player_id']
    assert sum(s['distance_metres'] for s in r['stats']['players'].values())>100


def test_acceleration_and_collective_cover():
    sim=ContinuousSimulator(*teams_from_catalog(),seed=8)
    for _ in range(20):
        old={pid:a['vel'][:] for pid,a in sim.actors.items()}
        sim.decide();sim.move_players()
        for pid,a in sim.actors.items():
            assert hypot(a['vel'][0]-old[pid][0],a['vel'][1]-old[pid][1])<=12/60+.001
    carrier=next(a for a in sim.actors.values() if a['player']['position']=='MID')
    sim.restart=None;sim.take(carrier);sim.decide()
    defenders=sim.active_actors(sim.opposition(carrier['team']))
    assert sum(a['state']=='PRESSING' for a in defenders)==1
    assert any(a['state']=='MARKING' for a in defenders)


def test_messi_number_and_all_set_piece_preferences():
    teams=teams_from_catalog()
    import json
    from pathlib import Path
    catalog=json.loads((Path(__file__).resolve().parents[1]/'data/players.json').read_text(encoding='utf-8'))
    teams[0]['players'][-1]=next(p for p in catalog if p['name']=='Lionel Messi')
    sim=ContinuousSimulator(*teams,seed=8)
    messi=next(p for p in sim.teams[0]['players'] if p['name']=='Lionel Messi')
    assert messi['shirt_number']==10
    assert len({p['shirt_number'] for p in sim.teams[0]['players']})==5
    for kind,attribute in [('corner','corners'),('free_kick','free_kicks'),('penalty','penalties')]:
        assert set_piece_taker(sim.teams[0]['players'],attribute)['id']==messi['id']
        sim.restart_play(sim.teams[0],kind,[89,32]);assert sim.restart['taker']==messi['id']
    sim.dismissed.add(messi['id']);sim.restart_play(sim.teams[0],'penalty',[89,32])
    assert sim.restart['taker']!=messi['id']


def test_estimates_are_explicit_and_registered_values_take_priority():
    player=teams_from_catalog()[0]['players'][1]
    before=deepcopy(player);estimated=profile(player)
    assert player==before and all(s=='estimated' for s in estimated['sources'].values())
    player['attributes']={'pace':98,'acceleration':95,'defending':93}
    result=profile(player)
    assert result['values']['pace']==98 and result['sources']['pace']=='registered'
    assert result['sources']['passing']=='estimated'


def test_replay_is_bounded_no_future_results_and_recoverable(physical_match):
    r=deepcopy(physical_match);r.update(finished=False,title='Final')
    cup=dict(matches=[r],current=0,cursor=0,next_at=0,speed='normal',completed=False)
    assert public_tournament(cup)['matches'][0]['events']==[]
    for i in range(12):
        advance(cup,DEFAULTS,float(i))
        live=public_tournament(cup)['matches'][0]
        assert live['winner_id'] is None and 'seed' not in live
        assert all(e['time']<=live['replay']['to_time'] for e in live['events'])
        assert all(live['replay']['from_time']-.001<=f['t']<=live['replay']['to_time']+.001 for f in live['replay']['frames'])
        assert len(live['replay']['frames'])<=int(live['replay']['rate']*20)+2
        assert live['replay']['rate']==r['events'][-1]['time']/180
        assert public_tournament(deepcopy(cup))==public_tournament(cup)


def test_shot_ai_prefers_quality_and_respects_actual_defensive_cover():
    sim=ContinuousSimulator(*teams_from_catalog(),seed=5)
    attacker=next(a for a in sim.actors.values() if a['index']==0 and a['player']['position']=='FWD')
    attacker['pos']=[78.,32.]
    values=attacker['player']['simulation_profile']['values']
    values['finishing']=45;low=sim.shot_opportunity(attacker)
    values['finishing']=95;high=sim.shot_opportunity(attacker)
    assert high>low>0
    defender=next(a for a in sim.actors.values() if a['index']==1 and a['player']['position']=='DEF')
    defender['pos']=[86.,32.]
    defense=defender['player']['simulation_profile']['values']
    defense['defending']=25;weak_cover=sim.shot_opportunity(attacker)
    defense['defending']=95;strong_cover=sim.shot_opportunity(attacker)
    assert strong_cover<weak_cover<high


def test_technical_quality_tends_to_retain_possession_and_create_more_shots():
    teams=teams_from_catalog()
    for team,quality in zip(teams,[88,72]):
        for p in team['players']:p.update(overall=quality,attributes={})
    results=[simulate_match(*teams,seed=seed) for seed in range(6)]
    assert sum(r['stats']['teams']['a']['possession_pct'] for r in results)/len(results)>52
    assert sum(r['stats']['teams']['a']['shots'] for r in results)>sum(r['stats']['teams']['b']['shots'] for r in results)


def test_dense_frames_include_every_match_second_and_normal_rate(physical_match):
    seconds={int(f['clock_seconds']+1e-6) for f in physical_match['frames']}
    assert seconds==set(range(physical_match['duration']*60+1))


def test_accelerated_field_and_clock_share_the_three_minute_timeline(physical_match):
    r=deepcopy(physical_match);r.update(finished=False,title='Final')
    cup=dict(matches=[r],current=0,cursor=0,next_at=0,speed='normal',completed=False)
    for second in range(181):
        advance(cup,DEFAULTS,float(second))
        if second<178:assert not cup['completed']
    assert cup['completed']
    assert r['frames'][-1]['t']>90*2  # More actual movement than the previous engine.
