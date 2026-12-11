import pytest
from app.game import Game, RuleError
from app.storage import Storage


@pytest.fixture
def setup(tmp_path):
    store = Storage(tmp_path / 'test.db')
    clock = [1000.0]
    game = Game(store, clock=lambda: clock[0])
    room, host = game.join('Manager 1')
    for i in range(2, 5):
        game.join(f'Manager {i}', room['code'])
    for m in room['members']:
        m['connected'] = True
    yield game, room, host, clock
    store.close()


def start(setup):
    game, room, host, clock = setup
    game.action(room, host, 'start')
    return setup


def expire(game, room, clock):
    clock[0] = room['auction']['deadline']
    assert game.tick(room)


def test_room_capacity_identity_and_privacy(setup):
    game, room, host, _ = setup
    assert len(room['code']) == 6
    assert len(room['members']) == 4
    with pytest.raises(RuleError):
        game.join('Fifth', room['code'])
    assert game.member(room, host['token']) is host
    with pytest.raises(RuleError):
        game.member(room, 'fake')
    assert 'token' not in str(game.public(room))


def test_host_and_connected_requirement(setup):
    game, room, host, _ = setup
    with pytest.raises(RuleError):
        game.action(room, room['members'][1], 'start')
    host['connected'] = False
    with pytest.raises(RuleError):
        game.action(room, host, 'start')


@pytest.mark.parametrize('amount', [51, 0, -1, True, 1.5, '2', None])
def test_invalid_bid(setup, amount):
    game, room, host, _ = start(setup)
    with pytest.raises(RuleError):
        game.action(room, host, 'bid', room['auction']['id'], amount)
    assert host['coins'] == 50 and room['auction']['bid'] == 0


def test_competing_and_stale_bids(setup):
    game, room, host, clock = start(setup)
    auction_id = room['auction']['id']
    game.action(room, host, 'bid', auction_id, 10)
    with pytest.raises(RuleError):
        game.action(room, room['members'][1], 'bid', auction_id, 10)
    game.action(room, room['members'][1], 'bid', auction_id, 11)
    expire(game, room, clock)
    assert host['coins'] == 50
    assert room['members'][1]['coins'] == 39
    assert len(room['members'][1]['team']) == 1
    with pytest.raises(RuleError):
        game.action(room, host, 'bid', auction_id, 12)


def test_spend_all_and_slot_limit(setup):
    game, room, host, clock = start(setup)
    game.action(room, host, 'bid', room['auction']['id'], 50)
    expire(game, room, clock)
    assert host['coins'] == 0
    host['coins'] = 10  # Isolate slot constraint from balance constraint.
    with pytest.raises(RuleError, match='vaga'):
        game.action(room, host, 'bid', room['auction']['id'], 1)


def test_deadline_and_pass(setup):
    game, room, host, clock = start(setup)
    game.action(room, host, 'pass', room['auction']['id'])
    with pytest.raises(RuleError, match='passou'):
        game.action(room, host, 'bid', room['auction']['id'], 1)
    clock[0] = room['auction']['deadline']
    with pytest.raises(RuleError, match='tempo'):
        game.action(room, room['members'][1], 'bid', room['auction']['id'], 1)
    game.tick(room)
    game.action(room, host, 'bid', room['auction']['id'], 1)


def test_full_draft_reserves_and_exclusivity(setup):
    game, room, host, clock = start(setup)
    count = 0
    while room['phase'] == 'auction':
        # Buy once every round, all other slots must be filled by reserves.
        if len(host['team']) == room['round']:
            game.action(room, host, 'bid', room['auction']['id'], 1)
        expire(game, room, clock)
        count += 1
    assert count == 30
    ids = [s['player']['id'] for m in room['members'] for s in m['team']]
    assert len(ids) == len(set(ids)) == 20
    for m in room['members']:
        assert [s['player']['position'] for s in m['team']] == ['GK', 'DEF', 'MID', 'FWD', 'FWD']
    assert host['coins'] == 45
    assert all(s['reserve'] and s['price'] == 0 for m in room['members'][1:] for s in m['team'])
    assert all(s['player']['id'] in {p['id'] for p in game.catalog} for m in room['members'] for s in m['team'])
    assert len(game.catalog) >= 50


def test_restart_persistence(setup):
    game, room, host, clock = start(setup)
    game.action(room, host, 'bid', room['auction']['id'], 7)
    restored = Game(game.storage, clock=lambda: clock[0])
    loaded = restored.room(room['code'])
    assert restored.member(loaded, host['token'])['id'] == host['id']
    assert loaded['auction']['bid'] == 7
    assert not any(m['connected'] for m in loaded['members'])
