"""Append-only, hash-chained audit log. SQLite triggers refuse edits; the chain catches the rest."""

from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
from typing import Any

GENESIS = "0" * 64
SCHEMA = """
CREATE TABLE audit (seq INTEGER PRIMARY KEY, actor TEXT NOT NULL, action TEXT NOT NULL,
  payload TEXT NOT NULL, prev TEXT NOT NULL, hash TEXT NOT NULL);
CREATE TRIGGER no_update BEFORE UPDATE ON audit BEGIN SELECT RAISE(ABORT, 'append-only'); END;
CREATE TRIGGER no_delete BEFORE DELETE ON audit BEGIN SELECT RAISE(ABORT, 'append-only'); END;
"""


def digest(e: dict[str, Any]) -> str:
    body = [e["seq"], e["actor"], e["action"], e["payload"], e["prev"]]
    return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()


def verify(rows: list[dict[str, Any]]) -> dict[str, Any]:
    prev = GENESIS
    for e in rows:
        if e["prev"] != prev or digest(e) != e["hash"]:
            return {"ok": False, "entries": len(rows), "bad_seq": e["seq"]}
        prev = e["hash"]
    return {"ok": True, "entries": len(rows), "bad_seq": None}


class Log:
    def __init__(self) -> None:
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.db.executescript(SCHEMA)
        self.lock = threading.Lock()

    def append(self, actor: str, action: str, payload: dict[str, Any]) -> dict[str, Any]:
        with self.lock:
            last = self.db.execute("SELECT seq, hash FROM audit ORDER BY seq DESC LIMIT 1").fetchone()
            e = {"seq": last[0] + 1 if last else 1, "actor": actor, "action": action,
                 "payload": payload, "prev": last[1] if last else GENESIS}
            e["hash"] = digest(e)
            self.db.execute("INSERT INTO audit VALUES (?,?,?,?,?,?)",
                            (e["seq"], actor, action, json.dumps(payload), e["prev"], e["hash"]))
            return e

    def rows(self) -> list[dict[str, Any]]:
        cur = self.db.execute("SELECT seq,actor,action,payload,prev,hash FROM audit ORDER BY seq")
        keys = ("seq", "actor", "action", "payload", "prev", "hash")
        return [{**dict(zip(keys, r, strict=True)), "payload": json.loads(r[3])} for r in cur]
