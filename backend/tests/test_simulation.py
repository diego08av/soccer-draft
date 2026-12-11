import json
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
import pytest

from app.simulation.config import SimulationConfig
from app.simulation.engine import Simulator, simulate_match, summarize
from app.simulation.narration import narrate


@pytest.fixture
def teams():
    players = json.loads((Path(__file__).resolve().parents[1] / 'data/players.json').read_text(encoding='utf-8'))
    pools = {pos: [p for p in players if p['position'] == pos] for pos in ['GK','DEF','MID','FWD']}
    return [dict(id=tid, name=tid, tactic='balanced', players=deepcopy([pools['GK'][i],pools['DEF'][i],pools['MID'][i],*pools['FWD'][i*2:i*2+2]])) for i,tid in enumerate(['a','b'])]



def test_seeded_reproduction_and_configuration(teams):
    assert simulate_match(*teams, seed=123) == simulate_match(*teams, seed=123)
    assert simulate_match(*teams, seed=123)['events'] != simulate_match(*teams, seed=124)['events']
    with pytest.raises(ValueError):
        simulate_match(teams[0], teams[0], seed=1)
    teams[0]['players'].pop()
    with pytest.raises(ValueError):
        simulate_match(*teams, seed=1)


@pytest.mark.parametrize('seed', range(12))
def test_events_stats_and_assists_are_consistent(teams, seed):
    result = simulate_match(*teams, seed=seed)
    events = result['events']
    assert [e['minute'] for e in events] == sorted(e['minute'] for e in events)
    assert [e['id'] for e in events] == list(range(len(events)))
    assert result['stats'] == summarize(events, result['teams'])
    assert result['winner_id'] in ['a', 'b'] and events[-1]['type'] == 'fulltime'
    assert 93 <= result['duration'] <= 128
    for team in teams:
        tid = team['id']
        stats = result['stats']['teams'][tid]
        assert stats['goals'] == result['score'][tid]
        assert stats['shots'] >= stats['shots_on_target'] >= stats['goals']
        assert stats['completed_passes'] <= stats['passes']
        assert stats['goals'] == sum(result['stats']['players'][p['id']]['goals'] for p in team['players'])
    for e in events:
        if e['type'] == 'goal':
            shot = events[e['shot_id']]
            assert shot['type'] == 'shot' and shot['on_target']
            assert shot['player_id'] == e['player_id'] and shot['team_id'] == e['team_id']
            if e['penalty']:
                assert e['assist_id'] is None
            if e['assist_id']:
                assert e['assist_id'] != e['player_id']
                assert any(p['type'] == 'pass' and p['success'] and p['target_id'] == e['player_id'] and p['player_id'] == e['assist_id'] and 0 <= e['time']-p['time'] < 8 for p in events[:e['id']])
        if e['type'] == 'shot' and e['on_target']:
            outcomes = [x for x in events if x['type'] in ('goal', 'save', 'block') and x.get('shot_id') == e['id']]
            assert len(outcomes) <= 1
        if e['type'] == 'red_card':
            assert not any(x.get('player_id') == e['player_id'] for x in events[e['id']+1:])
    names = {p['id']: p['name'] for t in teams for p in t['players']}
    assert all(narrate(e, names, {'a': 'Alpha', 'b': 'Beta'}) for e in events if e['type']!='tracking')


def test_extra_time_shootout_terminates_without_inflating_goals(teams):
    config = replace(SimulationConfig(), shot_base=0, foul_chance=0, counter_chance=0, chance_floor=0)
    result = simulate_match(*teams, seed=5, config=config)
    assert result['score'] == {'a': 0, 'b': 0}
    assert result['shootout']['a'] != result['shootout']['b']
    assert any(e['type'] == 'extra_time_start' for e in result['events'])
    assert any(e['type'] == 'shootout_start' for e in result['events'])
    assert all(s['goals'] == 0 for s in result['stats']['players'].values())


def test_fatigue_tactics_and_strength_advantage(teams):
    simulator = Simulator(*teams, seed=1)
    player = teams[0]['players'][0]
    fresh = simulator.ability(player, 'reflexes')
    simulator.minute = 90
    assert simulator.ability(player, 'reflexes') < fresh
    assert simulator.tactical({**teams[0], 'tactic': 'attacking'}) > simulator.tactical(teams[0])
    # Broad guardrail, not a claim of statistical calibration to professional football.
    for t, quality in zip(teams, [92, 64]):
        for p in t['players']:
            p['overall'] = quality
            p['attributes'] = {k: quality if v is not None else None for k, v in p['attributes'].items()}
    wins = sum(simulate_match(*teams, seed=seed)['winner_id'] == 'a' for seed in range(80))
    assert 48 < wins <= 80  # A 28-point gap can dominate all sampled spatial matches.
    for t in teams:
        for p in t['players']:
            p['overall']=80
            p['attributes']={}
    # Competitive teams remain stochastic, rather than assigning a fixed winner.
    assert {simulate_match(*teams,seed=seed)['winner_id'] for seed in range(10)}=={'a','b'}
