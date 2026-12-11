import json
from pathlib import Path
from app.tournament.service import create_tournament, advance, public_tournament
from app.settings import DEFAULTS
from app.game import Game, RuleError
from app.storage import Storage
import pytest


def test_tournament_playback_privacy_recovery_and_awards(tmp_path):
    store = Storage(tmp_path / 'cup.db')
    now = [1000.0]
    game = Game(store, clock=lambda: now[0])
    room, host = game.join('Manager 1')
    for i in range(3):
        game.join(f'Manager {i+2}', room['code'])
    room['phase'], room['round'] = 'teams', 5
    for m in room['members']:
        game.tournament_action(room, m, 'complete_team')
    game.tournament_action(room, host, 'start_tournament')
    public = game.public(room)['tournament']
    assert len(public['matches']) == 2
    assert public['matches'][0]['events'] == []
    assert public['matches'][0]['winner_id'] is None
    assert public['matches'][0]['score'] == {t['id']: 0 for t in public['matches'][0]['teams']}
    assert 'seed' not in public and 'awards' in public and public['awards'] is None
    with pytest.raises(RuleError):
        game.tournament_action(room, room['members'][1], 'playback_speed', 'instant')
    # Persisted events and playback position survive a backend restart.
    game.tick(room)
    restored = Game(store, clock=lambda: now[0])
    loaded = restored.room(room['code'])
    assert loaded['tournament'] == room['tournament']
    assert restored.public(loaded)['tournament'] == game.public(room)['tournament']
    before = room['tournament']['matches'][0]['events']
    game.tournament_action(room, host, 'playback_speed', 'instant')
    for _ in range(3):
        game.tick(room)
    assert room['phase'] == 'finished'
    assert room['tournament']['matches'][0]['events'] == before
    public = game.public(room)['tournament']
    assert public['completed'] and len(public['matches']) == 3
    assert len({public['champion_id'], public['runner_up_id']}) == 2
    semis = {m['winner_id'] for m in public['matches'][:2]}
    assert {t['id'] for t in public['matches'][2]['teams']} == semis
    goals = sum(sum(m['score'].values()) for m in public['matches'])
    assert sum(row['stats']['goals'] for row in public['awards']['leaderboard']) == goals
    assert len(public['awards']['leaderboard']) == 20
    store.close()
