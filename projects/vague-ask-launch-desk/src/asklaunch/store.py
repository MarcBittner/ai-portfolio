"""Desks as event lists in SQLite. The pair (desk, seq) is unique, so two writers cannot both add step 7."""
import json
import os
import sqlite3
import tempfile
import time
from contextlib import closing
from pathlib import Path

KEEP_SECONDS = 24 * 3600
MAX_DESKS = 400


class Stale(Exception):
    pass


def path() -> Path:
    return Path(os.environ.get("TMPDIR") or tempfile.gettempdir()) / "vague-ask-launch-desk.db"


def connect() -> sqlite3.Connection:
    return sqlite3.connect(path(), timeout=10, isolation_level=None)


def start() -> None:
    """A fresh file at each start. Browsers bring their desks back."""
    for suffix in ("", "-wal", "-shm", "-journal"):
        Path(str(path()) + suffix).unlink(missing_ok=True)
    with closing(connect()) as c:
        c.executescript("""
            PRAGMA journal_mode = WAL;
            CREATE TABLE desk (id TEXT PRIMARY KEY, used REAL NOT NULL);
            CREATE TABLE event (desk TEXT NOT NULL REFERENCES desk(id), seq INTEGER NOT NULL, body TEXT NOT NULL,
                                PRIMARY KEY (desk, seq)) WITHOUT ROWID;
        """)


def create(desk: str, events: list[dict]) -> bool:
    """False when the desk is already there."""
    now = time.time()
    with closing(connect()) as c:
        c.execute("BEGIN IMMEDIATE")
        new = c.execute("INSERT OR IGNORE INTO desk VALUES (?, ?)", (desk, now)).rowcount == 1
        if new:
            c.executemany("INSERT INTO event VALUES (?, ?, ?)",
                          [(desk, i, json.dumps(e)) for i, e in enumerate(events, 1)])
            old = [r[0] for r in c.execute(
                "SELECT id FROM desk WHERE used < ? OR id NOT IN (SELECT id FROM desk ORDER BY used DESC LIMIT ?)",
                (now - KEEP_SECONDS, MAX_DESKS))]
            for name in old:
                c.execute("DELETE FROM event WHERE desk = ?", (name,))
                c.execute("DELETE FROM desk WHERE id = ?", (name,))
        c.execute("COMMIT")
        return new


def events(desk: str) -> list[dict] | None:
    with closing(connect()) as c:
        if not c.execute("SELECT 1 FROM desk WHERE id = ?", (desk,)).fetchone():
            return None
        return [json.loads(r[0]) for r in c.execute("SELECT body FROM event WHERE desk = ? ORDER BY seq", (desk,))]


def append(desk: str, seq: int, event: dict) -> None:
    """Adds step `seq`, or raises Stale when somebody else added it first."""
    with closing(connect()) as c:
        c.execute("BEGIN IMMEDIATE")
        try:
            last = c.execute("SELECT coalesce(max(seq), 0) FROM event WHERE desk = ?", (desk,)).fetchone()[0]
            known = c.execute("UPDATE desk SET used = ? WHERE id = ?", (time.time(), desk)).rowcount
            if not known or last != seq - 1:
                raise Stale
            c.execute("INSERT INTO event VALUES (?, ?, ?)", (desk, seq, json.dumps(event)))
            c.execute("COMMIT")
        except BaseException:
            c.execute("ROLLBACK")
            raise


def forget(desk: str) -> None:
    with closing(connect()) as c:
        c.execute("DELETE FROM event WHERE desk = ?", (desk,))
        c.execute("DELETE FROM desk WHERE id = ?", (desk,))
