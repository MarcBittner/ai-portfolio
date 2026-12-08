"""SQLite run store: run state, ordered steps, an idempotent side-effect ledger and household notes."""
from __future__ import annotations

import json
import sqlite3
import threading


class Store:
    def __init__(self, path: str = ":memory:") -> None:
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.lock = threading.RLock()
        with self.lock:
            self.db.executescript(
                "create table if not exists runs(id text primary key, body text);"
                "create table if not exists effects(key text primary key, run_id text, kind text, payload text);"
                "create table if not exists notes(id integer primary key autoincrement, household text, body text);"
            )

    def save_run(self, run: dict) -> None:
        with self.lock:
            self.db.execute("insert or replace into runs values (?,?)", (run["id"], json.dumps(run)))
            self.db.commit()

    def load_run(self, run_id: str) -> dict | None:
        with self.lock:
            row = self.db.execute("select body from runs where id=?", (run_id,)).fetchone()
        return json.loads(row[0]) if row else None

    def effect(self, key: str, run_id: str, kind: str, payload: dict) -> bool:
        """Insert once per key; returns False when the effect already exists."""
        with self.lock:
            cur = self.db.execute("insert or ignore into effects values (?,?,?,?)",
                                  (key, run_id, kind, json.dumps(payload, sort_keys=True)))
            self.db.commit()
            return cur.rowcount == 1

    def effects(self, run_id: str) -> list[dict]:
        with self.lock:
            rows = self.db.execute("select kind, payload from effects where run_id=? order by rowid",
                                   (run_id,)).fetchall()
        return [{"kind": k, "payload": json.loads(p)} for k, p in rows]

    def add_note(self, household: str, body: str) -> None:
        with self.lock:
            self.db.execute("insert into notes(household, body) values (?,?)", (household, body))
            self.db.commit()

    def notes(self, households: list[str]) -> list[str]:
        marks = ",".join("?" for _ in households)
        with self.lock:
            rows = self.db.execute(f"select body from notes where household in ({marks}) order by id",
                                   households).fetchall()
        return [r[0] for r in rows]

    def prune(self, keep: int = 300) -> None:
        with self.lock:
            self.db.execute("delete from runs where rowid not in (select rowid from runs order by rowid desc limit ?)",
                            (keep,))
            self.db.commit()
