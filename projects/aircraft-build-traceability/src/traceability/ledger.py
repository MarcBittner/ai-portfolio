"""Append-only, hash-chained history: each record's hash covers the record before it."""
import hashlib
import json
import sqlite3
from datetime import UTC, datetime

GENESIS = "0" * 64


def digest(prev: str, seq: int, at: str, actor: str, action: str, serial: str | None, detail: str) -> str:
    return hashlib.sha256(json.dumps([prev, seq, at, actor, action, serial, detail]).encode()).hexdigest()


def append(c: sqlite3.Connection, actor: str, action: str, serial: str | None = None, **detail) -> None:
    last = c.execute("SELECT seq, hash FROM events ORDER BY seq DESC LIMIT 1").fetchone()
    seq, prev = (last["seq"] + 1, last["hash"]) if last else (1, GENESIS)
    at = datetime.now(UTC).isoformat(timespec="seconds")
    body = json.dumps(detail, sort_keys=True)
    c.execute("INSERT INTO events VALUES (?,?,?,?,?,?,?,?)",
              (seq, at, actor, action, serial, body, prev, digest(prev, seq, at, actor, action, serial, body)))


def verify(c: sqlite3.Connection) -> dict:
    prev, n = GENESIS, 0
    for n, e in enumerate(c.execute("SELECT * FROM events ORDER BY seq"), 1):
        expected = digest(prev, e["seq"], e["at"], e["actor"], e["action"], e["serial"], e["detail"])
        if e["seq"] != n or e["prev"] != prev or e["hash"] != expected:
            return {"ok": False, "records": n, "broken_at": e["seq"], "head": prev}
        prev = e["hash"]
    return {"ok": True, "records": n, "broken_at": None, "head": prev}
