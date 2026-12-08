"""SQLite journal: stages, calls, applied side effects and an event counter per run."""

from __future__ import annotations

import json
import sqlite3
import threading
from typing import Any

SCHEMA = """
CREATE TABLE stages(run TEXT, task TEXT, stage TEXT, status TEXT, detail TEXT,
  tokens INTEGER DEFAULT 0, cost REAL DEFAULT 0, ms INTEGER DEFAULT 0, tier TEXT DEFAULT '',
  PRIMARY KEY(run, task, stage));
CREATE TABLE calls(id INTEGER PRIMARY KEY AUTOINCREMENT, run TEXT, task TEXT, stage TEXT,
  seq INTEGER, tool TEXT, args TEXT, status TEXT, result TEXT DEFAULT '', note TEXT DEFAULT '',
  UNIQUE(run, task, stage, seq));
CREATE TABLE effects(run TEXT, key TEXT, tool TEXT, args TEXT, PRIMARY KEY(run, key));
CREATE TABLE events(run TEXT, seq INTEGER, text TEXT);
"""


class Store:
    def __init__(self) -> None:
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        self.lock = threading.RLock()

    def q(self, sql: str, *params: Any) -> list[sqlite3.Row]:
        with self.lock:
            return self.db.execute(sql, params).fetchall()

    def x(self, sql: str, *params: Any) -> int:
        with self.lock:
            cur = self.db.execute(sql, params)
            self.db.commit()
            return cur.rowcount

    def event(self, run: str, text: str) -> None:
        with self.lock:
            n = self.db.execute("SELECT COUNT(*) FROM events WHERE run=?", (run,)).fetchone()[0]
            self.db.execute("INSERT INTO events VALUES(?,?,?)", (run, n + 1, text))
            self.db.commit()

    def version(self, run: str) -> int:
        return self.q("SELECT COUNT(*) AS n FROM events WHERE run=?", run)[0]["n"]

    def drop(self, run: str) -> None:
        for t in ("stages", "calls", "effects", "events"):
            self.x(f"DELETE FROM {t} WHERE run=?", run)


def dumps(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"))
