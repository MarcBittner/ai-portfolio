"""SQLite journal: runs, ordered events, and the external-effects table."""

import json
import sqlite3
import threading
import time
import uuid


class Store:
    def __init__(self, path: str = ":memory:"):
        self.db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.lock = threading.RLock()
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY, scenario TEXT, config TEXT,
            status TEXT, reason TEXT, state TEXT, created REAL);
        CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY AUTOINCREMENT,
            run_id TEXT, kind TEXT, data TEXT);
        CREATE TABLE IF NOT EXISTS effects(idem_key TEXT PRIMARY KEY, run_id TEXT,
            kind TEXT, order_id TEXT, amount_cents INTEGER, recorded_cents INTEGER);
        CREATE TABLE IF NOT EXISTS attempts(id INTEGER PRIMARY KEY AUTOINCREMENT,
            run_id TEXT, kind TEXT, applied INTEGER);
        """)

    def create_run(self, scenario: str, config: dict, state: dict) -> str:
        rid = uuid.uuid4().hex[:10]
        with self.lock:
            self.db.execute(
                "INSERT INTO runs VALUES(?,?,?,?,?,?,?)",
                (rid, scenario, json.dumps(config), "running", "", json.dumps(state), time.time()),
            )
            self.db.execute("""DELETE FROM runs WHERE id NOT IN
                (SELECT id FROM runs ORDER BY created DESC LIMIT 400)""")
        return rid

    def run(self, rid: str) -> dict | None:
        with self.lock:
            r = self.db.execute("SELECT * FROM runs WHERE id=?", (rid,)).fetchone()
        if not r:
            return None
        d = dict(r)
        d["config"] = json.loads(d["config"])
        d["state"] = json.loads(d["state"])
        return d

    def save(
        self,
        rid: str,
        state: dict | None = None,
        status: str | None = None,
        reason: str | None = None,
    ) -> None:
        with self.lock:
            if state is not None:
                self.db.execute("UPDATE runs SET state=? WHERE id=?", (json.dumps(state), rid))
            if status is not None:
                self.db.execute(
                    "UPDATE runs SET status=?, reason=? WHERE id=?", (status, reason or "", rid)
                )

    def event(self, rid: str, kind: str, **data) -> int:
        with self.lock:
            cur = self.db.execute(
                "INSERT INTO events(run_id, kind, data) VALUES(?,?,?)",
                (rid, kind, json.dumps(data)),
            )
            return cur.lastrowid

    def events(self, rid: str, after: int = 0) -> list[dict]:
        with self.lock:
            rows = self.db.execute(
                "SELECT id, kind, data FROM events WHERE run_id=? AND id>? ORDER BY id",
                (rid, after),
            ).fetchall()
        return [{"id": r["id"], "kind": r["kind"], **json.loads(r["data"])} for r in rows]

    def apply_effect(
        self, rid: str, key: str, kind: str, order_id: str, amount: int, recorded: int
    ) -> bool:
        """Insert once per idempotency key. False means the effect already existed."""
        with self.lock:
            cur = self.db.execute(
                "INSERT OR IGNORE INTO effects VALUES(?,?,?,?,?,?)",
                (key, rid, kind, order_id, amount, recorded),
            )
            applied = cur.rowcount == 1
            self.db.execute(
                "INSERT INTO attempts(run_id, kind, applied) VALUES(?,?,?)",
                (rid, kind, int(applied)),
            )
            return applied

    def effects(self, rid: str) -> list[dict]:
        with self.lock:
            rows = self.db.execute(
                "SELECT * FROM effects WHERE run_id=? ORDER BY rowid", (rid,)
            ).fetchall()
        return [dict(r) for r in rows]

    def attempts(self, rid: str) -> int:
        with self.lock:
            return self.db.execute(
                "SELECT COUNT(*) FROM attempts WHERE run_id=?", (rid,)
            ).fetchone()[0]
