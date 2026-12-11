"""Server-owned tournament, persisted results and synchronized playback cursor."""
from collections import defaultdict

from ..settings import SPEEDS
from ..simulation.engine import simulate_match, summarize
from ..simulation.narration import narrate
from ..simulation.pitch import project_pitch

# Seconds of viewing per game minute. Normal: roughly three minutes per match.
CONTINUOUS_SPEEDS = dict(slow=4., normal=2., fast=1., instant=0.)


def playback_rate(current, speed):
    duration=CONTINUOUS_SPEEDS[speed]
    if not duration:return 0.
    if current.get('engine')=='continuous-2d-v3':
        # Compress the entire match, including extra time/shootout, into the
        # requested wall duration. Actors, ball, clock and events share this rate.
        return current['events'][-1]['time']/(90*duration)
    return current['minute_seconds']/duration


def team_from_member(member):
    return dict(id=member['id'], name=member['name'], players=[s['player'] for s in member['team']],
                tactic=member.get('tactic', 'balanced'))


def match(home, away, seed, style, title):
    result = simulate_match(home, away, seed, style)
    names = {p['id']: p['name'] for t in result['teams'] for p in t['players']}
    teams = {t['id']: t['name'] for t in result['teams']}
    for event in result['events']:
        event['text'] = narrate(event, names, teams)
    if not result.get('engine','').startswith('continuous-2d-'):
        project_pitch(result['teams'], result['events'])
    return {**result, 'title': title, 'finished': False}


def create_tournament(members, settings, seed, now):
    teams = [team_from_member(m) for m in members]
    if len(teams) not in (2, 4):
        raise ValueError('O campeonato precisa de dois ou quatro times.')
    matches = [match(teams[0], teams[1], seed, settings['simulation_style'], 'Final')] if len(teams) == 2 else [match(teams[0], teams[1], seed, settings['simulation_style'], 'Semifinal 1'),
               match(teams[2], teams[3], seed+1, settings['simulation_style'], 'Semifinal 2')]
    pending_final = None
    if len(teams) == 4:
        winners = [next(t for t in m['teams'] if t['id'] == m['winner_id']) for m in matches]
        pending_final = match(*winners, seed+2, settings['simulation_style'], 'Final')
    return dict(seed=seed, matches=matches, pending_final=pending_final, current=0, cursor=0, next_at=now,
                speed=settings['narration_speed'], completed=False)


def advance(tournament, settings, now):
    if tournament['completed'] or now < tournament['next_at']:
        return False
    current = tournament['matches'][tournament['current']]
    continuous = current.get('engine','').startswith('continuous-2d-')
    duration = CONTINUOUS_SPEEDS[tournament['speed']] if continuous else SPEEDS[tournament['speed']]
    interval = min(1.,duration) if continuous else duration
    due = tournament['next_at']
    events = current['events']
    start = tournament['cursor']
    if tournament['speed'] == 'instant':
        tournament['cursor'] = len(events)
    elif continuous:
        steps = min(4, 1+int(max(0, now-due)/interval))
        end = min(events[-1]['time'], tournament.get('replay_time', 0)+playback_rate(current,tournament['speed'])*interval*steps)
        tournament['replay_time'] = end
        while tournament['cursor'] < len(events) and events[tournament['cursor']]['time'] <= end:
            tournament['cursor'] += 1
    elif start < len(events):
        first = events[start]
        end = start+1
        # Shootout kicks are individual frames, so viewers can follow each kick.
        while end < len(events) and events[end]['minute'] == first['minute'] and events[end]['period'] == first['period'] and first['period'] != 'shootout':
            end += 1
        tournament['cursor'] = end
    if tournament['cursor'] >= len(events):
        current['finished'] = True
        if current['title'] == 'Final':
            tournament['completed'] = True
        else:
            tournament['current'] += 1
            tournament['cursor'] = 0
            tournament['replay_time'] = 0
            if tournament['current'] == 2:
                winners = [next(t for t in m['teams'] if t['id'] == m['winner_id']) for m in tournament['matches']]
                tournament['matches'].append(tournament.pop('pending_final', None) or match(*winners, tournament['seed']+2, settings['simulation_style'], 'Final'))
    # Preserve the playback cadence instead of accumulating every ticker/DB delay.
    tournament['next_at'] = due + interval*steps if continuous and interval and not current['finished'] else now + interval
    return True


def awards(matches):
    totals = defaultdict(lambda: defaultdict(int))
    players = {}
    for m in matches:
        for team in m['teams']:
            for player in team['players']:
                players[player['id']] = dict(player=player, manager=team['name'], team_id=team['id'])
        for pid, stat in m['stats']['players'].items():
            for key, value in stat.items():
                if type(value) in (int, float):
                    totals[pid][key] += value
    leaderboard = []
    for pid, stat in totals.items():
        rating = stat['goals']*5 + stat['assists']*3 + stat['saves']*1.5 + stat['tackles'] + stat['interceptions'] + stat['completed_passes']*.05 - stat['red_cards']*3
        leaderboard.append({**players[pid], 'stats': dict(stat), 'performance': round(rating, 2)})
    def best(key, candidates=leaderboard):
        ranked = sorted(candidates, key=lambda row: (-row['stats'].get(key, 0), row['player']['id']))
        return ranked[0] if ranked and ranked[0]['stats'].get(key, 0) > 0 else None
    keepers = [r for r in leaderboard if r['player']['position'] == 'GK']
    return dict(top_scorer=best('goals'), top_assister=best('assists'), best_keeper=best('saves', keepers),
                best_player=max(leaderboard, key=lambda row: row['performance']) if leaderboard else None,
                leaderboard=sorted(leaderboard, key=lambda row: -row['performance']))


def public_tournament(tournament):
    if not tournament:
        return None
    matches = []
    for i, m in enumerate(tournament['matches']):
        visible = m['events'] if m['finished'] else m['events'][:tournament['cursor']] if i == tournament['current'] else []
        stats = summarize(visible, m['teams'])
        frame_events = [e for e in visible if e['type'] != 'minute_end']
        last = frame_events[-1] if frame_events else None
        frames = [e for e in frame_events if e['minute'] == last['minute'] and e['period'] == last['period']] if last else []
        if last and last['period'] == 'shootout':
            frames = [last]
        matches.append(dict(title=m['title'], teams=m['teams'], events=visible,
                            finished=m['finished'], score={t['id']: stats['teams'][t['id']]['goals'] for t in m['teams']},
                            shootout={t['id']: sum(e['type'] == 'shootout_kick' and e['team_id'] == t['id'] and e.get('success', False) for e in visible) for t in m['teams']} if any(e['type'] == 'shootout_start' for e in visible) else None,
                            winner_id=m['winner_id'] if m['finished'] else None,
                            stats=stats, minute=visible[-1]['minute'] if visible else 0,
                            pitch_frames=[e for e in frames if 'pitch' in e]))
        if m.get('engine','').startswith('continuous-2d-'):
            end = (m['events'][-1]['time'] if m['finished'] else tournament.get('replay_time',0) if i==tournament['current'] else 0)
            duration = CONTINUOUS_SPEEDS[tournament['speed']]
            rate = playback_rate(m,tournament['speed'])
            start = max(0, end-max(2.,rate*2))
            # Bounded recovery window; never send future positions or future results.
            matches[-1]['replay'] = dict(engine=m['engine'], dt=m['physics_dt'],
                minute_seconds=m['minute_seconds'], rate=rate, from_time=start, to_time=end,
                frames=[f for f in m['frames'] if start-.001<=f['t']<=end+.001])
        # Keep historical narration compact; only the current visual frames carry coordinates.
        matches[-1]['events'] = [{k: v for k, v in e.items() if k not in ('pitch','distances')} for e in visible if e['type']!='tracking']
    final = tournament['matches'][-1] if tournament['completed'] else None
    return dict(matches=matches, current=tournament['current'], speed=tournament['speed'],
                completed=tournament['completed'], champion_id=final['winner_id'] if final else None,
                runner_up_id=next(t['id'] for t in final['teams'] if t['id'] != final['winner_id']) if final else None,
                awards=awards(tournament['matches']) if final else None)
