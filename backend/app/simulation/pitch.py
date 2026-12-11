"""Deterministic tactical projection of existing events; never changes match outcomes."""
from math import sin

BASE = {'GK': (7, 32), 'DEF': (24, 32), 'MID': (43, 32)}


def project_pitch(teams, events):
    lookup = {p['id']: (i, p) for i, team in enumerate(teams) for p in team['players']}
    team_index = {team['id']: i for i, team in enumerate(teams)}
    ball, dismissed = [50, 32], set()
    previous_period = None
    for event in events:
        kind, period = event['type'], event['period']
        flip = period in ('second_half', 'second_half_stoppage', 'extra_second_half')
        if previous_period != period:
            ball = [50, 32]
        previous_period = period
        actors = {}

        def direction(index):
            return 1 if (index == 0) != flip else -1

        def position(pid):
            index, player = lookup[pid]
            forward_index = [p['id'] for p in teams[index]['players'] if p['position'] == 'FWD']
            x, y = BASE.get(player['position'], (63, 19 if forward_index.index(pid) == 0 else 45)) if player['position'] == 'FWD' else BASE[player['position']]
            if direction(index) < 0:
                x, y = 100-x, 64-y
            if player['position'] != 'GK':
                x = max(4, min(96, x + direction(index) * (8 + sin(event['id']*.6 + x)*5)))
                y = max(4, min(60, y + sin(event['id']*.7 + y)*6))
            return [round(x, 2), round(y, 2)]

        pid, tid = event.get('player_id'), event.get('team_id')
        attack = direction(team_index.get(tid, 0))
        if pid in lookup:
            actors[pid] = position(pid)
            if kind in ('possession', 'dribble', 'counter_attack', 'tackle', 'interception', 'foul', 'save', 'corner', 'penalty_awarded'):
                ball = list(actors[pid])
                if kind in ('dribble', 'counter_attack'):
                    ball[0] = round(max(4, min(96, ball[0] + attack*10)), 2)
                    actors[pid] = list(ball)
                if kind == 'corner':
                    ball = [98 if attack > 0 else 2, 2 if event['id'] % 2 else 62]
                    actors[pid] = list(ball)
                if kind == 'penalty_awarded':
                    ball = [89 if attack > 0 else 11, 32]
            elif kind == 'pass' and event.get('target_id') in lookup:
                receiver = event['target_id']
                actors[receiver] = position(receiver)
                ball = list(actors[receiver])
            elif kind in ('shot', 'goal', 'woodwork', 'shootout_kick'):
                success = kind == 'goal' or (kind == 'shootout_kick' and event.get('success'))
                ball = [100 if attack > 0 else 0, 32 if success or event.get('on_target') else 22 if event['id'] % 2 else 42]
                if kind == 'woodwork':
                    ball[1] = 28.5
            elif kind == 'red_card':
                dismissed.add(pid)
        if kind in ('kickoff', 'halftime', 'extra_halftime', 'extra_time_start', 'shootout_start'):
            ball = [50, 32]
        event['pitch'] = dict(ball=list(ball), actors=actors, dismissed=sorted(dismissed), flipped=flip)
    return events
