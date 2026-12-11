import pytest
from app.game import Game, RuleError
from app.settings import DEFAULTS
from app.storage import Storage


def test_hide_overall_is_host_controlled_and_persisted(room_game):
    game,room,host,now=room_game
    assert room['settings']['hide_overall'] is False
    with pytest.raises(RuleError):
        game.configure(room,room['members'][1],{'hide_overall':True})
    game.configure(room,host,{'hide_overall':True})
    assert game.public(room)['settings']['hide_overall'] is True
    assert Game(game.storage).room(room['code'])['settings']['hide_overall'] is True
    with pytest.raises(RuleError):
        game.configure(room,host,{'hide_overall':1})


@pytest.fixture
def room_game(tmp_path):
    storage = Storage(tmp_path / 'settings.db')
    now = [1000.0]
    game = Game(storage, clock=lambda: now[0])
    room, host = game.join('Host')
    for n in range(3):
        game.join(f'Manager {n}', room['code'])
    for m in room['members']:
        m['connected'] = True
    yield game, room, host, now
    storage.close()


@pytest.mark.parametrize('patch', [{'starting_coins': -5}, {'starting_coins': True}, {'auction_seconds': 0},
                                  {'cards_per_round': 20}, {'cards_per_round': 3}, {'participants': 5},
                                  {'random_order': 1}, {'seed': 1}, {'match_minutes': 1},
                                  {'narration_speed': 'cheat'}, {'minimum_bid': 0}, {}])
def test_invalid_settings_are_atomic(room_game, patch):
    game, room, host, _ = room_game
    before = room['settings'].copy()
    with pytest.raises(RuleError):
        game.configure(room, host, patch)
    assert room['settings'] == before
    assert all(m['coins'] == 50 for m in room['members'])


def test_host_settings_and_bid_rules(room_game):
    game, room, host, now = room_game
    with pytest.raises(RuleError):
        game.configure(room, room['members'][1], {'starting_coins': 100})
    game.configure(room, host, {'starting_coins': 100, 'minimum_bid': 5, 'bid_increment': 5, 'auction_seconds': 30, 'cards_per_round': 8})
    assert all(m['coins'] == 100 for m in room['members'])
    game.action(room, host, 'start')
    assert len(room['queue']) == 7
    assert room['auction']['deadline'] == now[0] + 30
    with pytest.raises(RuleError):
        game.configure(room, host, {'starting_coins': 30})
    with pytest.raises(RuleError):
        game.action(room, host, 'bid', room['auction']['id'], 4)
    game.action(room, host, 'bid', room['auction']['id'], 5)
    with pytest.raises(RuleError):
        game.action(room, room['members'][1], 'bid', room['auction']['id'], 9)
    game.action(room, room['members'][1], 'bid', room['auction']['id'], 10)


def test_manual_reserves_keep_round_slots(room_game):
    game, room, host, now = room_game
    game.configure(room, host, {'auto_reserves': False, 'random_order': False, 'cards_per_round': 4})
    game.action(room, host, 'start')
    while room['phase'] == 'auction':
        if room['round'] == 2 and not host['team']:
            game.action(room, host, 'bid', room['auction']['id'], 1)
        now[0] = room['auction']['deadline']
        game.tick(room)
    assert len(host['team']) == 1 and host['team'][0]['slot'] == 2
    with pytest.raises(RuleError):
        game.tournament_action(room, host, 'start_tournament')
    for member in room['members']:
        game.tournament_action(room, member, 'complete_team')
        assert [s['slot'] for s in member['team']] == list(range(5))
    assert len({s['player']['id'] for m in room['members'] for s in m['team']}) == 20
    game.tournament_action(room, host, 'tactic', 'counter')
    assert host['tactic'] == 'counter'
    game.tournament_action(room, host, 'start_tournament')
    assert room['phase'] == 'tournament'
    with pytest.raises(RuleError):
        game.tournament_action(room, host, 'start_tournament')
    with pytest.raises(RuleError):
        game.tournament_action(room, host, 'tactic', 'attacking')


def test_legacy_rooms_load_without_resetting_balances(tmp_path):
    store = Storage(tmp_path / 'legacy.db')
    game = Game(store)
    room, host = game.join('Legacy')
    room.pop('settings'); room.pop('tournament')
    host['coins'] = 17
    host.pop('tactic')
    game.save(room)
    loaded = Game(store).room(room['code'])
    assert loaded['settings'] == DEFAULTS
    assert loaded['members'][0]['coins'] == 17
    assert loaded['members'][0]['token'] == host['token']
    store.close()
