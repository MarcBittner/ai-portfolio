"""Everything the agent knows lives in one SQLite file, so a run can go on in another process."""

import json
import os
import sqlite3
import tempfile
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from .reading import Line
from .site import LOG, NOW, TRUCKS, minutes

KEPT_VISITS = 200

SCHEMA = """
CREATE TABLE IF NOT EXISTS visit (id TEXT PRIMARY KEY, now INTEGER, seen REAL);
CREATE TABLE IF NOT EXISTS line (visit TEXT, number INTEGER, at TEXT, text TEXT, PRIMARY KEY (visit, number));
CREATE TABLE IF NOT EXISTS answer (visit TEXT, line INTEGER, value TEXT, PRIMARY KEY (visit, line));
CREATE TABLE IF NOT EXISTS position (visit TEXT, truck TEXT, unit TEXT, PRIMARY KEY (visit, truck));
CREATE TABLE IF NOT EXISTS run (id INTEGER PRIMARY KEY AUTOINCREMENT, visit TEXT, status TEXT, fault TEXT, lines INTEGER,
                                now INTEGER, error TEXT, result TEXT);
CREATE TABLE IF NOT EXISTS step (run INTEGER, key TEXT, number INTEGER, state TEXT, title TEXT, note TEXT, output TEXT,
                                 ms INTEGER, attempt INTEGER, PRIMARY KEY (run, key));
CREATE TABLE IF NOT EXISTS sent (run INTEGER PRIMARY KEY, visit TEXT, at TEXT, role TEXT, moves TEXT);
"""


class Store:
    def __init__(self, path: Path | None = None):
        self.path = path or Path(os.environ.get("TMPDIR") or tempfile.gettempdir()) / "hauldesk.db"
        self.lock = threading.RLock()
        self.db = sqlite3.connect(self.path, check_same_thread=False, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        # A run that was going when the server stopped can be taken up again from its journal.
        self.db.execute("UPDATE run SET status = 'stopped', error = 'The server restarted during the run.' WHERE status = 'running'")

    @contextmanager
    def change(self) -> Iterator[sqlite3.Connection]:
        with self.lock:
            self.db.execute("BEGIN IMMEDIATE")
            try:
                yield self.db
            except BaseException:
                self.db.execute("ROLLBACK")
                raise
            self.db.execute("COMMIT")

    def rows(self, sql: str, *args) -> list[sqlite3.Row]:
        with self.lock:
            return self.db.execute(sql, args).fetchall()

    def one(self, sql: str, *args) -> sqlite3.Row | None:
        found = self.rows(sql, *args)
        return found[0] if found else None

    def open_visit(self, visit: str) -> None:
        with self.change() as db:
            db.execute("INSERT INTO visit VALUES (?, ?, ?)", (visit, minutes(NOW), time.time()))
            db.executemany("INSERT INTO line VALUES (?, ?, ?, ?)", [(visit, n, *entry) for n, entry in enumerate(LOG, 1)])
            db.executemany("INSERT INTO position VALUES (?, ?, ?)", [(visit, t.id, t.at) for t in TRUCKS.values()])
            old = [r["id"] for r in db.execute("SELECT id FROM visit ORDER BY seen DESC LIMIT -1 OFFSET ?", (KEPT_VISITS,))]
            for gone in old:
                db.execute("DELETE FROM step WHERE run IN (SELECT id FROM run WHERE visit = ?)", (gone,))
                for table in ("line", "answer", "position", "run", "sent"):
                    db.execute(f"DELETE FROM {table} WHERE visit = ?", (gone,))
                db.execute("DELETE FROM visit WHERE id = ?", (gone,))

    def touch(self, visit: str) -> bool:
        with self.change() as db:
            return db.execute("UPDATE visit SET seen = ? WHERE id = ?", (time.time(), visit)).rowcount == 1

    def now(self, visit: str) -> int:
        return self.one("SELECT now FROM visit WHERE id = ?", visit)["now"]

    def lines(self, visit: str, up_to: int = 10_000) -> dict[int, Line]:
        found = self.rows("SELECT * FROM line WHERE visit = ? AND number <= ? ORDER BY number", visit, up_to)
        return {r["number"]: Line(r["number"], r["at"], r["text"]) for r in found}

    def answers(self, visit: str) -> dict[int, str]:
        return {r["line"]: r["value"] for r in self.rows("SELECT * FROM answer WHERE visit = ?", visit)}

    def positions(self, visit: str) -> dict[str, str]:
        return {r["truck"]: r["unit"] for r in self.rows("SELECT * FROM position WHERE visit = ? ORDER BY truck", visit)}

    def steps(self, run: int) -> list[dict]:
        return [{**dict(r), "output": json.loads(r["output"])} for r in self.rows("SELECT * FROM step WHERE run = ? ORDER BY number", run)]
