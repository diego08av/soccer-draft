import json
from copy import deepcopy

from app.storage import Storage


def sample():
    return dict(code='REPLAY', tournament=dict(matches=[dict(finished=False,
        frames=[dict(t=i/10,ball=[i,32],actors={}) for i in range(1000)])],
        pending_final=dict(finished=False,frames=[dict(t=0,ball=[50,32],actors={})]),cursor=0))


def test_ticks_write_only_progress_and_recover_all_frames(tmp_path):
    path=tmp_path/'replay.db'
    store=Storage(path)
    room=sample()
    original=deepcopy(room)
    store.save(room)
    assert room==original  # Disk references never enter public/in-memory state.
    statements=[]
    store.connection.set_trace_callback(statements.append)
    room['tournament']['cursor']=17
    room['tournament']['matches'][0]['finished']=True
    store.save(room)
    assert not any('INSERT INTO room_replays' in s for s in statements)
    disk=json.loads(store.connection.execute('SELECT state FROM rooms').fetchone()[0])
    assert 'frames' not in disk['tournament']['matches'][0]
    assert len(json.dumps(disk))<600
    store.close()
    restored=Storage(path)
    assert restored.load()['REPLAY']==room
    restored.close()


def test_legacy_inline_snapshots_migrate_on_next_save(tmp_path):
    store=Storage(tmp_path/'legacy.db')
    room=sample()
    store.connection.execute('INSERT INTO rooms VALUES (?,?)',(room['code'],json.dumps(room)))
    store.connection.commit()
    loaded=store.load()['REPLAY']
    assert loaded==room
    store.save(loaded)
    assert store.load()['REPLAY']==room
    assert store.connection.execute('SELECT COUNT(*) FROM room_replays').fetchone()[0]==2
    store.close()


def test_promoting_final_reuses_frames_and_new_cup_removes_old_payloads(tmp_path):
    store=Storage(tmp_path/'final.db')
    room=sample()
    store.save(room)
    cup=room['tournament']
    cup['matches'].append(cup.pop('pending_final'))
    store.save(room)
    assert store.connection.execute('SELECT COUNT(*) FROM room_replays').fetchone()[0]==2
    assert store.load()['REPLAY']==room
    room['tournament']=None
    store.save(room)
    assert store.connection.execute('SELECT COUNT(*) FROM room_replays').fetchone()[0]==0
    assert store.load()['REPLAY']==room
    store.close()
