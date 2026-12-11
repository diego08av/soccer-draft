"""Seeded chronological football simulation, independent of HTTP and the UI.

Every score/statistic is reduced from events. Shootouts do not inflate goals.
"""
from collections import Counter
from copy import deepcopy
from random import Random

from .config import SimulationConfig, STYLES, TACTICS, ROLE_WEIGHTS

TEAM_KEYS = ('possessions', 'passes', 'completed_passes', 'dribbles', 'tackles', 'interceptions',
             'shots', 'shots_on_target', 'saves', 'goals', 'fouls', 'yellow_cards', 'red_cards', 'corners', 'penalties',
             'blocks', 'possession_seconds', 'distance_metres')
PLAYER_KEYS = TEAM_KEYS + ('assists',)


def summarize(events, teams):
    """The same reducer feeds full results and partial live snapshots."""
    stats = {t['id']: {k: 0 for k in TEAM_KEYS} for t in teams}
    players = {p['id']: dict(player_id=p['id'], team_id=t['id'], name=p['name'],
                            **{k: 0 for k in PLAYER_KEYS}) for t in teams for p in t['players']}
    mapping = {'possession': 'possessions', 'pass': 'passes', 'pass_attempt': 'passes', 'dribble': 'dribbles',
               'tackle': 'tackles', 'interception': 'interceptions', 'shot': 'shots', 'save': 'saves',
               'goal': 'goals', 'foul': 'fouls', 'yellow_card': 'yellow_cards',
               'red_card': 'red_cards', 'corner': 'corners', 'penalty_awarded': 'penalties', 'block': 'blocks'}
    for event in events:
        tid, pid, kind = event.get('team_id'), event.get('player_id'), event['type']
        if kind == 'tracking':
            for tracked, metres in event['distances'].items():
                players[tracked]['distance_metres'] += metres
                stats[players[tracked]['team_id']]['distance_metres'] += metres
            for tracked, seconds in event.get('possessions', {}).items():
                players[tracked]['possession_seconds'] += seconds
                stats[players[tracked]['team_id']]['possession_seconds'] += seconds
            continue
        if kind not in mapping:
            continue
        key = mapping[kind]
        if not (kind=='pass' and 'launch_id' in event):
            stats[tid][key] += 1
            if pid in players:
                players[pid][key] += 1
        if kind == 'possession':
            seconds = event.get('seconds', 1)
            stats[tid]['possession_seconds'] += seconds
            players[pid]['possession_seconds'] += seconds
        if kind == 'pass' and event.get('success'):
            stats[tid]['completed_passes'] += 1
            players[pid]['completed_passes'] += 1
        if kind == 'shot' and event.get('on_target'):
            stats[tid]['shots_on_target'] += 1
            players[pid]['shots_on_target'] += 1
        if kind == 'goal' and event.get('assist_id'):
            players[event['assist_id']]['assists'] += 1
    total = sum(s['possession_seconds'] for s in stats.values())
    for s in stats.values():
        s['possession_pct'] = round(100 * s['possession_seconds'] / total, 1) if total else 50
        s['distance_metres'] = round(s['distance_metres'], 1)
    for s in players.values():
        s['distance_metres'] = round(s['distance_metres'], 1)
    return dict(teams=stats, players=players)


class Simulator:
    def __init__(self, home, away, seed, style='balanced', config=None):
        self.teams = deepcopy([home, away])
        self.rng, self.config = Random(seed), config or SimulationConfig()
        self.style, self.seed = STYLES[style], seed
        self.events, self.score = [], {home['id']: 0, away['id']: 0}
        self.yellow, self.dismissed = Counter(), set()
        self.minute, self.period = 0, 'first_half'
        for team in self.teams:
            if len(team['players']) != 5 or not any(p['position'] == 'GK' for p in team['players']):
                raise ValueError('Cada time precisa de cinco jogadores, incluindo goleiro.')
            if team.get('tactic', 'balanced') not in TACTICS:
                raise ValueError('Tática inválida.')
        ids = [p['id'] for t in self.teams for p in t['players']]
        if len(ids) != len(set(ids)):
            raise ValueError('Jogadores duplicados entre os times.')

    def emit(self, kind, team=None, player=None, **data):
        event = dict(id=len(self.events), minute=self.minute, period=self.period, type=kind,
                     team_id=team['id'] if team else None, player_id=player['id'] if player else None, **data)
        self.events.append(event)
        return event

    def chance(self, value):
        c = self.config
        return self.rng.random() < max(c.chance_floor, min(c.chance_ceiling, value))

    def ability(self, player, attribute):
        c = self.config
        fatigue = min(c.maximum_fatigue, self.minute * c.fatigue_per_minute * (c.stamina_baseline - c.reference_stamina / c.stamina_divisor))
        return player['overall'] * (1-fatigue)

    def active(self, team, field_only=True):
        return [p for p in team['players'] if p['id'] not in self.dismissed and (not field_only or p['position'] != 'GK')]

    def choose(self, team, attribute, field_only=True):
        candidates = self.active(team, field_only)
        return self.rng.choices(candidates, weights=[max(1, self.ability(p, attribute)) * ROLE_WEIGHTS.get(attribute, {}).get(p['position'], 1) for p in candidates])[0] if candidates else None

    def chemistry(self, team):
        counts = Counter(p['club'] for p in team['players'] if p.get('club') and not p['club'].startswith('Não informad'))
        nations = Counter(p.get('nationality') for p in team['players'] if p.get('nationality') and not p['nationality'].startswith('Não informad'))
        return (sum(n * (n - 1) for n in counts.values()) + sum(n * (n - 1) for n in nations.values())) / 40

    def tactical(self, team, attack=True):
        return TACTICS[team.get('tactic', 'balanced')][0 if attack else 1] * self.config.tactical_scale

    def contest(self, base, attacker, attack_attr, defender, defend_attr, team=None):
        bonus = self.chemistry(team) * self.config.chemistry_scale + self.tactical(team) if team else 0
        physical = self.config.physical_weight * (self.ability(attacker, 'physical') - self.ability(defender, 'physical'))
        return self.chance(base + (self.ability(attacker, attack_attr) - self.ability(defender, defend_attr) + physical) / self.config.attribute_scale + bonus)

    def keeper(self, team):
        # A field player takes goalkeeping duties if the goalkeeper is dismissed.
        active = self.active(team, False)
        return next((p for p in active if p['position'] == 'GK'), active[0] if active else None)

    def shot(self, team, opposition, shooter, assist=None, penalty=False):
        keeper = self.keeper(opposition)
        if not keeper:
            return
        on_target = penalty or self.chance(self.config.on_target_base + (self.ability(shooter, 'finishing') - 75) / self.config.attribute_scale)
        shot = self.emit('shot', team, shooter, on_target=on_target, penalty=penalty)
        if not on_target:
            if self.chance(self.config.woodwork_chance):
                self.emit('woodwork', team, shooter, shot_id=shot['id'])
            return
        base = self.config.shootout_base if penalty else self.config.goal_base
        if self.contest(base, shooter, 'finishing', keeper, 'reflexes', team):
            self.score[team['id']] += 1
            self.emit('goal', team, shooter, assist_id=assist['id'] if assist and not penalty and assist['id'] != shooter['id'] else None,
                      shot_id=shot['id'], penalty=penalty)
        else:
            self.emit('save', opposition, keeper, shot_id=shot['id'], difficult=self.ability(shooter, 'finishing') > self.ability(keeper, 'reflexes'))
            if not penalty and self.chance(self.config.corner_chance):
                self.emit('corner', team, shooter)
                aerial = self.choose(team, 'aerial')
                if aerial and self.chance(self.config.corner_header_chance):
                    self.shot(team, opposition, aerial)  # Corner shot, no invented assist.

    def play_minute(self):
        weights = []
        for t in self.teams:
            active = self.active(t)
            weights.append(max(1, sum(self.ability(p, 'passing') for p in active) * (1 + self.chemistry(t) * self.config.possession_chemistry + self.tactical(t))))
        index = self.rng.choices([0, 1], weights=weights)[0]
        team, opposition = self.teams[index], self.teams[1-index]
        creator, defender = self.choose(team, 'passing'), self.choose(opposition, 'defending')
        if not creator or not defender:
            return
        self.emit('possession', team, creator)
        if self.chance(self.config.foul_chance):
            self.emit('foul', opposition, defender)
            if self.chance(self.config.red_chance):
                self.dismissed.add(defender['id'])
                self.emit('red_card', opposition, defender, reason='direct')
            elif self.chance(self.config.yellow_chance):
                self.yellow[defender['id']] += 1
                self.emit('yellow_card', opposition, defender)
                if self.yellow[defender['id']] >= 2:
                    self.dismissed.add(defender['id'])
                    self.emit('red_card', opposition, defender, reason='second_yellow')
            if self.chance(self.config.penalty_chance):
                self.emit('penalty_awarded', team, creator)
                self.shot(team, opposition, self.choose(team, 'finishing'), penalty=True)
                return
            if defender['id'] in self.dismissed:
                defender = self.choose(opposition, 'defending')
                if not defender:
                    return
        shooter = self.choose(team, 'finishing')
        receivers = [p for p in self.active(team) if p['id'] != creator['id']]
        if not shooter or not receivers:
            return
        receiver = shooter if shooter['id'] != creator['id'] else self.rng.choice(receivers)
        passed = self.contest(self.config.pass_base, creator, 'passing', defender, 'positioning', team)
        self.emit('pass', team, creator, target_id=receiver['id'], success=passed, long=self.chance(self.config.long_pass_chance))
        if not passed:
            self.emit('interception', opposition, defender)
            if self.chance(self.config.counter_chance):
                counter = self.choose(opposition, 'pace')
                self.emit('counter_attack', opposition, counter)
                if self.contest(self.config.counter_shot_base, counter, 'pace', receiver, 'defending', opposition):
                    self.shot(opposition, team, counter)
            return
        if self.chance(self.config.dribble_chance):
            success = self.contest(self.config.dribble_base, receiver, 'dribbling', defender, 'defending', team)
            self.emit('dribble', team, receiver, success=success)
            if not success:
                self.emit('tackle', opposition, defender)
                return
        if self.chance(self.config.shot_base * self.style + self.tactical(team) - self.tactical(opposition, False)):
            self.shot(team, opposition, receiver, assist=creator)

    def segment(self, length, period):
        self.period = period
        for _ in range(length):
            self.minute += 1
            self.play_minute()
            self.emit('minute_end')

    def shootout(self):
        self.period = 'shootout'
        self.emit('shootout_start')
        score = {t['id']: 0 for t in self.teams}
        kicks = [0, 0]
        for pair in range(5 + self.config.max_sudden_death_pairs):
            for i, team in enumerate(self.teams):
                takers = sorted(self.active(team, False), key=lambda p: -self.ability(p, 'finishing'))
                taker = takers[pair % len(takers)]
                keeper = self.keeper(self.teams[1-i])
                success = self.contest(self.config.shootout_base, taker, 'finishing', keeper, 'reflexes')
                kicks[i] += 1
                score[team['id']] += int(success)
                self.emit('shootout_kick', team, taker, success=success, kick=kicks[i])
                a, b = [score[t['id']] for t in self.teams]
                if pair < 5 and (a > b + max(0, 5-kicks[1]) or b > a + max(0, 5-kicks[0])):
                    return score
            if pair >= 4 and len(set(score.values())) != 1:
                return score
        # Finite protection against pathological equal kicks: another valid pair,
        # explicitly recorded, decides by weighted finishing/reflexes strength.
        strengths = [sum(self.ability(p, 'finishing') for p in self.active(t, False)) for t in self.teams]
        winner = self.rng.choices([0, 1], weights=strengths)[0]
        for i, t in enumerate(self.teams):
            p = self.choose(t, 'finishing', False)
            success = i == winner
            score[t['id']] += int(success)
            self.emit('shootout_kick', t, p, success=success, kick=kicks[i]+1, safety_tiebreak=True)
        return score

    def run(self):
        self.emit('kickoff')
        self.segment(45, 'first_half')
        added = self.rng.randint(1, 3)
        self.emit('stoppage_time', minutes=added)
        self.segment(added, 'first_half_stoppage')
        self.emit('halftime')
        self.segment(45, 'second_half')
        added = self.rng.randint(2, 5)
        self.emit('stoppage_time', minutes=added)
        self.segment(added, 'second_half_stoppage')
        shootout = None
        if len(set(self.score.values())) == 1:
            self.emit('extra_time_start')
            self.segment(self.config.extra_time_minutes // 2, 'extra_first_half')
            self.emit('extra_halftime')
            self.segment(self.config.extra_time_minutes // 2, 'extra_second_half')
        if len(set(self.score.values())) == 1:
            shootout = self.shootout()
        winner = getattr(self, 'safety_winner', None) or max(shootout or self.score, key=(shootout or self.score).get)
        self.emit('fulltime', winner_id=winner)
        return dict(seed=self.seed, teams=self.teams, events=self.events, score=self.score,
                    shootout=shootout, winner_id=winner, duration=self.minute,
                    stats=summarize(self.events, self.teams))


def simulate_match(home, away, seed, style='balanced', config=None):
    from .continuous import simulate_continuous
    return simulate_continuous(home, away, seed, style, config)
