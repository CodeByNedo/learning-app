"""Record active intervals; the browser splits them at local calendar midnights."""
import json


def register_session_segments(db):
    with db() as c:
        if 'segments_json' not in {r['name'] for r in c.execute('PRAGMA table_info(sessions)')}:
            c.execute('ALTER TABLE sessions ADD COLUMN segments_json TEXT')
        c.execute("""CREATE TABLE IF NOT EXISTS active_segments (
            id INTEGER PRIMARY KEY, session_started_at TEXT NOT NULL, start_at REAL NOT NULL,
            seconds INTEGER NOT NULL)""")


def close_segment(c, timer, total):
    if timer['segment_at'] is not None:
        seconds=max(0,total-timer['elapsed_seconds'])
        if seconds:
            c.execute('INSERT INTO active_segments(session_started_at,start_at,seconds) VALUES(?,?,?)',
                      (timer['started_at'],timer['segment_at'],seconds))


def saved_segments(c, timer):
    return json.dumps([dict(r) for r in c.execute('SELECT start_at,seconds FROM active_segments WHERE session_started_at=? ORDER BY id', (timer['started_at'],))])
