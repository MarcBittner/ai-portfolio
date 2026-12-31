"""SQLite log of checks. Keeps rule ids and outcomes only, never what a visitor typed."""

from __future__ import annotations

import sqlite3
import threading

SCHEMA = """
CREATE TABLE checks (id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL DEFAULT (time('now')),
                     deal TEXT NOT NULL, outcome TEXT NOT NULL CHECK (outcome IN ('ready','ask','stop','restructure')));
CREATE TABLE findings (check_id INTEGER NOT NULL REFERENCES checks(id) ON DELETE CASCADE,
                       rule TEXT NOT NULL, level TEXT NOT NULL);
"""
KEEP = 200


class Store:
    def __init__(self) -> None:
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.db.execute("PRAGMA foreign_keys = ON")
        self.db.executescript(SCHEMA)
        self.lock = threading.Lock()

    def add(self, deal: str, outcome: str, findings: list[dict]) -> int:
        with self.lock, self.db:
            cid = self.db.execute("INSERT INTO checks (deal, outcome) VALUES (?, ?)", (deal, outcome)).lastrowid
            self.db.executemany("INSERT INTO findings VALUES (?, ?, ?)", [(cid, f["id"], f["level"]) for f in findings])
            self.db.execute("DELETE FROM checks WHERE id <= ?", (cid - KEEP,))
        return cid

    def summary(self) -> dict:
        with self.lock:
            recent = self.db.execute("SELECT id, at, deal, outcome FROM checks ORDER BY id DESC LIMIT 8").fetchall()
            rules = self.db.execute(
                "SELECT rule, COUNT(*) FROM findings GROUP BY rule ORDER BY 2 DESC, 1 LIMIT 6").fetchall()
        return {"recent": [dict(zip(("id", "at", "deal", "outcome"), r)) for r in recent],
                "rules": [{"rule": r, "count": n} for r, n in rules]}
