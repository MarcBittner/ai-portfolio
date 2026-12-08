"""SQLite run store. All run state lives here, so a crashed run resumes from the database alone."""

from __future__ import annotations

import hashlib
import json
import sqlite3
import threading

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY, tenant TEXT, task TEXT, prompt_name TEXT, prompt TEXT, cfg TEXT, mode TEXT,
  status TEXT, decision TEXT, decision_why TEXT, plan TEXT, plan_source TEXT, cursor INTEGER DEFAULT 0, crash_after INTEGER,
  crash_fired INTEGER DEFAULT 0, scanner INTEGER DEFAULT 1, naive INTEGER DEFAULT 0, summary TEXT DEFAULT '', summary_source TEXT DEFAULT '',
  draft TEXT DEFAULT '', visitor TEXT DEFAULT '', created REAL);
CREATE TABLE IF NOT EXISTS steps(run_id TEXT, idx INTEGER, tool TEXT, args TEXT, risk TEXT, status TEXT, obs TEXT DEFAULT '', ids TEXT DEFAULT '[]',
  note TEXT DEFAULT '', blocked TEXT DEFAULT '[]', approved INTEGER DEFAULT 0, PRIMARY KEY(run_id, idx));
CREATE TABLE IF NOT EXISTS effects(key TEXT PRIMARY KEY, run_id TEXT, idx INTEGER, payload TEXT);
CREATE TABLE IF NOT EXISTS audit(n INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT, idx INTEGER, event TEXT, detail TEXT);
"""


class Store:
    def __init__(self, path: str):
        self.path = path
        self.lock = threading.RLock()
        self.db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)

    def q(self, sql: str, *a) -> list[sqlite3.Row]:
        with self.lock:
            return self.db.execute(sql, a).fetchall()

    def x(self, sql: str, *a) -> int:
        with self.lock:
            return self.db.execute(sql, a).rowcount

    def run(self, rid: str) -> dict | None:
        r = self.q("SELECT * FROM runs WHERE id=?", rid)
        if not r:
            return None
        d = dict(r[0])
        d["plan"] = json.loads(d["plan"] or "[]")
        d["cfg"] = json.loads(d["cfg"])
        return d

    def set(self, rid: str, **kv) -> None:
        cols = ", ".join(f"{k}=?" for k in kv)
        self.x(f"UPDATE runs SET {cols} WHERE id=?", *[json.dumps(v) if k in ("plan", "cfg") else v for k, v in kv.items()], rid)

    def steps(self, rid: str) -> list[dict]:
        out = []
        for r in self.q("SELECT * FROM steps WHERE run_id=? ORDER BY idx", rid):
            d = dict(r)
            d["args"] = json.loads(d["args"])
            d["ids"] = json.loads(d["ids"])
            d["blocked"] = json.loads(d["blocked"])
            out.append(d)
        return out

    def audit(self, rid: str, idx: int, event: str, detail: str = "") -> None:
        self.x("INSERT INTO audit(run_id, idx, event, detail) VALUES(?,?,?,?)", rid, idx, event, detail)

    def audit_rows(self, rid: str) -> list[dict]:
        return [dict(r) for r in self.q("SELECT idx, event, detail FROM audit WHERE run_id=? ORDER BY n", rid)]

    def effects(self, rid: str) -> list[dict]:
        return [json.loads(r["payload"]) for r in self.q("SELECT payload FROM effects WHERE run_id=? ORDER BY idx, key", rid)]

    def apply_effect(self, key: str, rid: str, idx: int, payload: dict) -> bool:
        """True if the effect was applied now; False if this key already ran (replay after a crash)."""
        return (
            self.x(
                "INSERT OR IGNORE INTO effects(key, run_id, idx, payload) VALUES(?,?,?,?)",
                key,
                rid,
                idx,
                json.dumps(payload, sort_keys=True),
            )
            == 1
        )


def digest(effects: list[dict]) -> str:
    return hashlib.sha256(json.dumps(sorted(json.dumps(e, sort_keys=True) for e in effects)).encode()).hexdigest()[:16]
