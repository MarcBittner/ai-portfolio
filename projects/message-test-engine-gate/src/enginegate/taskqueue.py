"""A task queue in one SQLite file, shared by worker processes.

A task is leased, not removed. If the worker dies the lease runs out and another worker takes the task again, so a task
can run twice. A build that stores results by chunk is safe from that; one that appends is not.
"""

import sqlite3
import time
from contextlib import closing
from pathlib import Path

import numpy as np

SCHEMA = """
CREATE TABLE task (id INTEGER PRIMARY KEY, kind TEXT, number INTEGER, state TEXT DEFAULT 'waiting',
                   lease REAL DEFAULT 0, worker INTEGER, tries INTEGER DEFAULT 0);
CREATE TABLE result (task INTEGER PRIMARY KEY, worker INTEGER, body BLOB);
CREATE TABLE appended (task INTEGER, worker INTEGER, body BLOB);
"""


def connect(path: Path) -> sqlite3.Connection:
    db = sqlite3.connect(path, timeout=20, isolation_level=None)
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA synchronous=OFF")
    return db


def create(path: Path, tasks: list[tuple[str, int]]) -> None:
    with closing(connect(path)) as db:
        db.executescript(SCHEMA)
        db.executemany("INSERT INTO task (kind, number) VALUES (?, ?)", tasks)


def lease(db: sqlite3.Connection, worker: int, seconds: float) -> tuple[int, str, int] | None:
    now = time.time()
    row = db.execute(
        """UPDATE task SET state = 'leased', lease = ?, worker = ?, tries = tries + 1
           WHERE id = (SELECT id FROM task WHERE state = 'waiting' OR (state = 'leased' AND lease < ?)
                       ORDER BY id LIMIT 1)
           RETURNING id, kind, number""",
        (now + seconds, worker, now),
    ).fetchall()
    return row[0] if row else None


def finish(db: sqlite3.Connection, task: int, worker: int, body: bytes) -> None:
    """Result and state change in one commit. A second finish of the same task changes nothing."""
    db.execute("BEGIN IMMEDIATE")
    db.execute("INSERT OR IGNORE INTO result VALUES (?, ?, ?)", (task, worker, body))
    db.execute("UPDATE task SET state = 'done' WHERE id = ?", (task,))
    db.execute("COMMIT")


def append(db: sqlite3.Connection, task: int, worker: int, body: bytes) -> None:
    db.execute("INSERT INTO appended VALUES (?, ?, ?)", (task, worker, body))


def acknowledge(db: sqlite3.Connection, task: int) -> None:
    db.execute("UPDATE task SET state = 'done' WHERE id = ?", (task,))


def waiting(db: sqlite3.Connection) -> bool:
    return db.execute("SELECT EXISTS (SELECT 1 FROM task WHERE state != 'done')").fetchone()[0] == 1


def progress(db: sqlite3.Connection) -> list[dict]:
    rows = db.execute("SELECT number, state, worker, tries FROM task ORDER BY id")
    return [{"number": n, "state": s, "worker": w, "tries": t} for n, s, w, t in rows]


def collect(db: sqlite3.Connection, appended: bool) -> list[np.ndarray]:
    table = "appended" if appended else "result"
    return [np.frombuffer(body) for (body,) in db.execute(f"SELECT body FROM {table} ORDER BY task, rowid")]
