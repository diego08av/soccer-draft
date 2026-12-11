"""Compatibility ratings. Estimates never overwrite the owner's catalog."""
import unicodedata

ATTRIBUTES = ('pace', 'acceleration', 'finishing', 'passing', 'dribbling', 'defending',
              'physical', 'positioning', 'reflexes', 'stamina', 'aerial',
              'free_kicks', 'penalties', 'corners')
ROLE_OFFSETS = {
    'GK': dict(pace=-24, acceleration=-20, finishing=-40, passing=-12, dribbling=-30,
               defending=-10, reflexes=3, positioning=2),
    'DEF': dict(pace=-6, acceleration=-5, finishing=-20, passing=-5, dribbling=-12,
                defending=4, physical=4, positioning=3, reflexes=-45),
    'MID': dict(pace=-3, acceleration=-2, finishing=-7, passing=4, dribbling=2,
                defending=-10, positioning=3, reflexes=-45),
    'FWD': dict(pace=3, acceleration=3, finishing=4, passing=-5, dribbling=2,
                defending=-30, physical=-3, reflexes=-45),
}


def is_messi(player):
    name = ''.join(c for c in unicodedata.normalize('NFKD', player['name'].casefold())
                   if not unicodedata.combining(c))
    return name.strip() in ('lionel messi', 'messi')


def profile(player):
    registered = player.get('attributes') or {}
    values, sources = {}, {}
    for key in ATTRIBUTES:
        value = registered.get(key)
        if type(value) in (int, float) and 0 <= value <= 99:
            values[key], sources[key] = value, 'registered'
        else:
            values[key] = max(15, min(99, player['overall'] + ROLE_OFFSETS[player['position']].get(key, -4)))
            sources[key] = 'estimated'
    return dict(values=values, sources=sources, model='overall-role-v1',
                note='Estimativas de jogo por overall e posição; não são notas oficiais.')


def prepare_team(team):
    used = {10} if any(is_messi(p) for p in team['players']) else set()
    for player in team['players']:
        number = 10 if is_messi(player) else {'GK': 1, 'DEF': 4, 'MID': 8, 'FWD': 9}[player['position']]
        if not is_messi(player):
            while number in used:
                number += 1
        used.add(number)
        player['shirt_number'] = number
        player['simulation_profile'] = profile(player)
        player['set_piece_priority'] = is_messi(player)


def set_piece_taker(players, kind):
    candidates = [p for p in players if p['position'] != 'GK'] or players
    return max(candidates, key=lambda p: (is_messi(p), p['simulation_profile']['values'][kind], p['overall'], p['id']))
