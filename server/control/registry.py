"""SQLite registry of allocated stream paths, their publish tokens, and bindings.

One row per allocated path. A path is created (state=reserved) by /get_url, becomes
active when its camera publishes with the right token, and offline when it stops.
Sequential numbering is persisted so a path number is never reused.
"""

import os
import time
import secrets
import sqlite3
import threading
from typing import Optional, List, Dict, Any

DB_PATH = os.environ.get('DB', '/data/registry.db')
PATH_PREFIX = os.environ.get('PATH_PREFIX', 'pushedstream_')

_lock = threading.RLock()


def _conn():
    c = sqlite3.connect(DB_PATH, timeout=10)
    c.row_factory = sqlite3.Row
    c.execute('PRAGMA journal_mode=WAL')
    return c


def init():
    os.makedirs(os.path.dirname(DB_PATH) or '.', exist_ok=True)
    with _lock, _conn() as c:
        c.execute("""
            CREATE TABLE IF NOT EXISTS paths (
                path        TEXT PRIMARY KEY,
                token       TEXT NOT NULL,
                camera_id   TEXT,
                state       TEXT NOT NULL DEFAULT 'reserved',  -- reserved|active|offline
                bound_ip    TEXT,
                created_at  REAL NOT NULL,
                last_seen   REAL
            )
        """)
        c.execute("""
            CREATE TABLE IF NOT EXISTS counters (
                name  TEXT PRIMARY KEY,
                value INTEGER NOT NULL
            )
        """)
        c.execute("INSERT OR IGNORE INTO counters(name, value) VALUES ('path', 0)")


def _next_number(c) -> int:
    """Monotonic counter — never reuses a number even after deletes."""
    c.execute("UPDATE counters SET value = value + 1 WHERE name='path'")
    return c.execute("SELECT value FROM counters WHERE name='path'").fetchone()[0]


def allocate(camera_id: Optional[str] = None) -> Dict[str, Any]:
    with _lock, _conn() as c:
        n = _next_number(c)
        path = f"{PATH_PREFIX}{n}"
        token = secrets.token_urlsafe(16)
        c.execute(
            "INSERT INTO paths(path, token, camera_id, state, created_at) "
            "VALUES (?,?,?,?,?)",
            (path, token, camera_id, 'reserved', time.time()),
        )
        return {'path': path, 'token': token, 'camera_id': camera_id}


def get(path: str) -> Optional[Dict[str, Any]]:
    with _lock, _conn() as c:
        row = c.execute("SELECT * FROM paths WHERE path=?", (path,)).fetchone()
        return dict(row) if row else None


def mark_active(path: str, ip: Optional[str] = None):
    with _lock, _conn() as c:
        c.execute(
            "UPDATE paths SET state='active', last_seen=?, bound_ip=COALESCE(bound_ip, ?) "
            "WHERE path=?",
            (time.time(), ip, path),
        )


def mark_state(path: str, state: str):
    with _lock, _conn() as c:
        c.execute("UPDATE paths SET state=?, last_seen=? WHERE path=?",
                  (state, time.time(), path))


def touch(path: str):
    with _lock, _conn() as c:
        c.execute("UPDATE paths SET last_seen=? WHERE path=?", (time.time(), path))


def list_all() -> List[Dict[str, Any]]:
    with _lock, _conn() as c:
        return [dict(r) for r in c.execute("SELECT * FROM paths ORDER BY created_at").fetchall()]


def remove(path: str) -> bool:
    with _lock, _conn() as c:
        cur = c.execute("DELETE FROM paths WHERE path=?", (path,))
        return cur.rowcount > 0
