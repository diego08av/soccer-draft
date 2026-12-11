import pytest
from app.game import Game, RuleError
from app.storage import Storage
from app.tournament.service import create_tournament
from app.settings import DEFAULTS
from app.main import create_app
from fastapi.testclient import TestClient


def prepare(tmp_path, people, auto=True):
    store = Storage(tmp_path / f'players-{people}.db')
    now = [1000.0]
    game = Game(store, clock=lambda: now[0])
    room, host = game.join('Host')
    game.configure(room, host, {'participants': people, 'cards_per_round': 2 if people == 2 else 4,
                                'auto_reserves': auto, 'narration_speed': 'instant'})
    for n in range(people-1):
        game.join(f'Guest {n}', room['code'])
    for member in room['members']:
        member['connected'] = True
    return store, game, room, host, now


@pytest.mark.parametrize('people', [2, 3, 4])
def test_complete_draft_and_tournament_for_each_count(tmp_path, people):
    store, game, room, host, now = prepare(tmp_path, people)
    try:
        with pytest.raises(RuleError):
            game.join('Extra', room['code'])
        game.action(room, host, 'start')
        assert len(room['members']) == (2 if people == 2 else 4)
        assert sum(m.get('is_bot', False) for m in room['members']) == (1 if people == 3 else 0)
        ticks = 0
        while room['phase'] == 'auction':
            now[0] += 2
            game.tick(room)
            ticks += 1
            assert ticks < 1000
        assert all(len(m['team']) == 5 and m['coins'] >= 0 for m in room['members'])
        signings = [s['player']['id'] for m in room['members'] for s in m['team']]
        assert len(signings) == len(set(signings))
        if people == 3:
            bot = room['members'][-1]
            assert any(h['winner'] == bot['id'] for h in room['history'])
            assert 'bot_state' not in game.public(room)
            with pytest.raises(RuleError):
                game.member(room, bot['token'])
        game.tournament_action(room, host, 'start_tournament')
        assert len(room['tournament']['matches']) == (1 if people == 2 else 2)
        while room['phase'] == 'tournament':
            game.tick(room)
        public = game.public(room)['tournament']
        assert len(public['matches']) == (1 if people == 2 else 3)
        assert public['matches'][-1]['title'] == 'Final'
        assert public['completed'] and public['champion_id'] != public['runner_up_id']
        assert len(public['awards']['leaderboard']) == 5 * len(room['members'])
    finally:
        store.close()


def test_bot_respects_bid_cap_deadlines_and_reconnect(tmp_path):
    store, game, room, host, now = prepare(tmp_path, 3)
    try:
        game.action(room, host, 'start')
        bot = room['members'][-1]
        assert not game.tick(room)  # Schedule the bot's first decision.
        now[0] += 2
        assert game.tick(room)
        assert room['auction']['leader'] == bot['id']
        high_bid = room['bot_state']['ceiling'] + 1
        game.action(room, host, 'bid', room['auction']['id'], high_bid)
        now[0] += 2
        assert game.tick(room)
        assert bot['id'] in room['auction']['passed']
        assert bot['coins'] == 50
        now[0] = room['auction']['deadline']
        game.tick(room)
        assert host['coins'] == 50-high_bid
        restored = Game(store, clock=lambda: now[0])
        loaded = restored.room(room['code'])
        assert loaded['members'][-1]['is_bot'] and loaded['members'][-1]['connected']
        assert not any(m['connected'] for m in loaded['members'][:-1])
        assert len([m for m in loaded['members'] if m.get('is_bot')]) == 1
    finally:
        store.close()


def test_manual_reserves_do_not_stall_bot_team(tmp_path):
    store, game, room, host, now = prepare(tmp_path, 3, auto=False)
    try:
        game.action(room, host, 'start')
        while room['phase'] == 'auction':
            now[0] = room['auction']['deadline']
            game.tick(room)
        assert len(room['members'][-1]['team']) == 5
        assert all(len(m['team']) == 0 for m in room['members'][:-1])
        for member in room['members'][:-1]:
            game.tournament_action(room, member, 'complete_team')
        game.tournament_action(room, host, 'start_tournament')
        assert room['phase'] == 'tournament'
    finally:
        store.close()


def test_capacity_change_is_atomic_and_no_humans_removed(tmp_path):
    store, game, room, host, now = prepare(tmp_path, 3)
    try:
        before = room['settings'].copy()
        with pytest.raises(RuleError):
            game.configure(room, host, {'participants': 2})
        assert room['settings'] == before and len(room['members']) == 3
        with pytest.raises(RuleError):
            game.configure(room, host, {'cards_per_round': 2})
    finally:
        store.close()


def test_switching_from_duel_restores_minimum_four_cards(tmp_path):
    store, game, room, host, now = prepare(tmp_path, 2)
    try:
        game.configure(room, host, {'participants': 3})
        assert room['settings']['cards_per_round'] == 4
        assert room['settings']['tournament_format'] == 'semifinals_final'
        with pytest.raises(RuleError):
            game.action(room, host, 'start')
        assert not any(m.get('is_bot') for m in room['members'])
    finally:
        store.close()


def test_two_clients_can_start_through_websocket(tmp_path):
    with TestClient(create_app(tmp_path / 'duel-api.db')) as client:
        a = client.post('/api/rooms', json={'name': 'A'}).json()
        code = a['code']
        b = client.post(f'/api/rooms/{code}/join', json={'name': 'B'}).json()
        with client.websocket_connect(f'/ws/{code}') as first, client.websocket_connect(f'/ws/{code}') as second:
            first.send_json({'token': a['token']}); first.receive_json()
            second.send_json({'token': b['token']}); second.receive_json(); first.receive_json()
            first.send_json({'type': 'settings', 'settings': {'participants': 2, 'cards_per_round': 3}})
            state = first.receive_json()['room']; second.receive_json()
            assert state['settings']['tournament_format'] == 'final_only'
            first.send_json({'type': 'start'})
            state = first.receive_json()['room']; second.receive_json()
            assert state['phase'] == 'auction' and len(state['members']) == 2
            assert state['cards_left'] == 2
