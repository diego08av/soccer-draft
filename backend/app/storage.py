"""SQLite snapshots: only server-owned state is persisted."""
import json
import sqlite3
import re
import uuid


class Storage:
    def __init__(self, path):
        self.connection = sqlite3.connect(path, check_same_thread=False)
        self.connection.execute('CREATE TABLE IF NOT EXISTS rooms (code TEXT PRIMARY KEY, state TEXT NOT NULL)')
        self.connection.execute('CREATE TABLE IF NOT EXISTS room_replays (room_code TEXT NOT NULL, replay_key TEXT NOT NULL, frames TEXT NOT NULL, PRIMARY KEY (room_code, replay_key))')
        self._replay_cache = {}
        self.connection.execute('CREATE TABLE IF NOT EXISTS catalog_overrides (id TEXT PRIMARY KEY, data TEXT NOT NULL)')
        self.connection.execute('CREATE TABLE IF NOT EXISTS catalog_audit (id INTEGER PRIMARY KEY, player_id TEXT NOT NULL, changed_at TEXT NOT NULL, previous TEXT, current TEXT NOT NULL)')
        self.connection.commit()

    def load(self):
        rooms = {}
        for code, state in self.connection.execute('SELECT code, state FROM rooms'):
            room = json.loads(state)
            cup = room.get('tournament')
            if cup:
                for match in [*cup['matches'], cup.get('pending_final')]:
                    if match and '_replay_key' in match:
                        key = match.pop('_replay_key')
                        row = self.connection.execute('SELECT frames FROM room_replays WHERE room_code=? AND replay_key=?', (code,key)).fetchone()
                        if row is None:
                            raise ValueError(f'Replay ausente na sala {code}.')
                        match['frames'] = json.loads(row[0])
                        self._replay_cache.setdefault(code,{})[id(match['frames'])] = (match['frames'],key)
            rooms[code] = room
        return rooms

    def save(self, room):
        # Match frames are immutable after preparation. Persist them once; ticks
        # only update the compact room/playback state. Both writes are atomic.
        code = room['code']
        cache = self._replay_cache.setdefault(code,{})
        active = {}
        pending = []
        def snapshot_match(match):
            if not match or not match.get('frames'):
                return match
            frames = match['frames']
            entry = cache.get(id(frames))
            if entry is None or entry[0] is not frames:
                entry = (frames, uuid.uuid4().hex)
                pending.append((code,entry[1],json.dumps(frames,separators=(',',':'))))
            active[id(frames)] = entry
            return {**{k:v for k,v in match.items() if k!='frames'}, '_replay_key':entry[1]}
        snapshot = room
        if room.get('tournament'):
            cup = room['tournament']
            snapshot = {**room, 'tournament': {**cup, 'matches':[snapshot_match(m) for m in cup['matches']]}}
            if cup.get('pending_final'):
                snapshot['tournament']['pending_final'] = snapshot_match(cup['pending_final'])
        state = json.dumps(snapshot,separators=(',',':'))
        with self.connection:
            self.connection.executemany('INSERT INTO room_replays VALUES (?, ?, ?)', pending)
            self.connection.execute('INSERT OR REPLACE INTO rooms VALUES (?, ?)', (code,state))
            keys = [entry[1] for entry in active.values()]
            if keys:
                self.connection.execute(f'DELETE FROM room_replays WHERE room_code=? AND replay_key NOT IN ({",".join("?" for _ in keys)})', [code,*keys])
            else:
                self.connection.execute('DELETE FROM room_replays WHERE room_code=?', (code,))
        self._replay_cache[code] = active

    def close(self):
        self.connection.close()

    def catalog(self, base):
        overrides = {pid: json.loads(data) for pid, data in self.connection.execute('SELECT id, data FROM catalog_overrides')}
        ids = {p['id'] for p in base}
        replaces_legacy = any(p.get('catalog_version') == 'spreadsheet-170-v1' for p in base)
        return [overrides.get(p['id'], p) for p in base] + [p for pid, p in overrides.items() if pid not in ids and (not replaces_legacy or p.get('catalog_version') == 'spreadsheet-170-v1')]

    def save_player(self, player, previous, changed_at):
        with self.connection:
            self.connection.execute('INSERT OR REPLACE INTO catalog_overrides VALUES (?, ?)', (player['id'], json.dumps(player)))
            self.connection.execute('INSERT INTO catalog_audit(player_id, changed_at, previous, current) VALUES (?, ?, ?, ?)',
                                    (player['id'], changed_at, json.dumps(previous), json.dumps(player)))
