"""SQLite state per visitor session: overrides, chased masses, hash-chained audit."""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import threading
import time

_lock = threading.Lock()
_db = sqlite3.connect(os.environ.get("DB_PATH", ":memory:"), check_same_thread=False)
_db.executescript("""
CREATE TABLE IF NOT EXISTS overrides(sid TEXT, line_id TEXT, factor_id TEXT, by TEXT, reason TEXT, ts REAL,
  PRIMARY KEY(sid, line_id));
CREATE TABLE IF NOT EXISTS masses(sid TEXT, line_id TEXT, mass_g REAL, source TEXT, PRIMARY KEY(sid, line_id));
CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY AUTOINCREMENT, sid TEXT, ts REAL, action TEXT,
  detail TEXT, prev TEXT, hash TEXT);
""")


def _audit(sid: str, action: str, detail: dict) -> None:
    row = _db.execute("SELECT hash FROM audit WHERE sid=? ORDER BY id DESC LIMIT 1", (sid,)).fetchone()
    prev = row[0] if row else ""
    ts = round(time.time(), 3)
    body = json.dumps(detail, sort_keys=True)
    h = hashlib.sha256(f"{prev}|{ts}|{action}|{body}".encode()).hexdigest()[:16]
    _db.execute("INSERT INTO audit(sid,ts,action,detail,prev,hash) VALUES(?,?,?,?,?,?)",
                (sid, ts, action, body, prev, h))


def log(sid: str, action: str, detail: dict) -> None:
    with _lock:
        _audit(sid, action, detail)
        _db.commit()


def set_override(sid: str, line_id: str, factor_id: str, by: str, reason: str, before: str | None) -> None:
    with _lock:
        _db.execute("INSERT OR REPLACE INTO overrides VALUES(?,?,?,?,?,?)",
                    (sid, line_id, factor_id, by, reason, time.time()))
        _audit(sid, "override", {"line": line_id, "from": before, "to": factor_id, "by": by, "reason": reason})
        _db.commit()


def overrides(sid: str) -> dict[str, dict]:
    with _lock:
        rows = _db.execute("SELECT line_id,factor_id,by,reason FROM overrides WHERE sid=?", (sid,)).fetchall()
    return {r[0]: {"factor_id": r[1], "by": r[2], "reason": r[3]} for r in rows}


def set_mass(sid: str, line_id: str, mass_g: float, source: str) -> None:
    with _lock:
        _db.execute("INSERT OR REPLACE INTO masses VALUES(?,?,?,?)", (sid, line_id, mass_g, source))
        _db.commit()


def masses(sid: str) -> dict[str, dict]:
    with _lock:
        rows = _db.execute("SELECT line_id,mass_g,source FROM masses WHERE sid=?", (sid,)).fetchall()
    return {r[0]: {"mass_g": r[1], "source": r[2]} for r in rows}


def audit(sid: str) -> dict:
    with _lock:
        rows = _db.execute("SELECT ts,action,detail,prev,hash FROM audit WHERE sid=? ORDER BY id", (sid,)).fetchall()
    ok, prev = True, ""
    out = []
    for ts, action, detail, p, h in rows:
        exp = hashlib.sha256(f"{prev}|{ts}|{action}|{detail}".encode()).hexdigest()[:16]
        ok = ok and p == prev and h == exp
        prev = h
        out.append({"ts": ts, "action": action, "detail": json.loads(detail), "hash": h})
    return {"entries": out, "chain_ok": ok}


def reset(sid: str) -> None:
    with _lock:
        for t in ("overrides", "masses"):
            _db.execute(f"DELETE FROM {t} WHERE sid=?", (sid,))
        _audit(sid, "reset", {})
        _db.commit()
