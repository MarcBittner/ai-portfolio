"""Shared state for planner, workers and verifier, kept in SQLite so a run survives
being inspected from several request threads. Swap the connection for Postgres in production."""
from __future__ import annotations

import json
import sqlite3
import threading


class Blackboard:
    def __init__(self) -> None:
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.db.executescript(
            "CREATE TABLE facts(k TEXT PRIMARY KEY, v TEXT);"
            "CREATE TABLE findings(id TEXT PRIMARY KEY, status TEXT, body TEXT);")
        self.lock = threading.Lock()

    def post_fact(self, key: str, value) -> None:
        with self.lock:
            self.db.execute("INSERT OR REPLACE INTO facts VALUES(?,?)", (key, json.dumps(value)))

    def fact(self, key: str, default=None):
        with self.lock:
            row = self.db.execute("SELECT v FROM facts WHERE k=?", (key,)).fetchone()
        return json.loads(row[0]) if row else default

    def put_finding(self, f: dict) -> None:
        with self.lock:
            self.db.execute("INSERT OR REPLACE INTO findings VALUES(?,?,?)",
                            (f["id"], f["status"], json.dumps(f)))

    def findings(self, status: str | None = None) -> list[dict]:
        q, args = "SELECT body FROM findings", ()
        if status:
            q, args = q + " WHERE status=?", (status,)
        with self.lock:
            rows = self.db.execute(q + " ORDER BY rowid", args).fetchall()
        return [json.loads(r[0]) for r in rows]
