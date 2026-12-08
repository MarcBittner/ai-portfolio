"""Draw ledger. Portable SQL (BIGINT, TEXT) so the same statements run on Postgres; this demo
keeps it in an in-memory SQLite database that is rebuilt on start."""

import json
import sqlite3
import threading
from datetime import UTC, datetime

DDL = """
CREATE TABLE IF NOT EXISTS draws (
  id TEXT PRIMARY KEY, loan_id TEXT NOT NULL, decision TEXT NOT NULL,
  requested BIGINT NOT NULL, approved BIGINT NOT NULL, result TEXT NOT NULL,
  released BIGINT, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS audit (
  seq INTEGER PRIMARY KEY AUTOINCREMENT, draw_id TEXT NOT NULL, action TEXT NOT NULL,
  amount BIGINT NOT NULL, reason TEXT NOT NULL, at TEXT NOT NULL
);
"""

_lock = threading.Lock()
_conn = sqlite3.connect(":memory:", check_same_thread=False)
_conn.executescript(DDL)


def now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S")


def save_draw(loan_id: str, result: dict) -> str:
    with _lock:
        n = _conn.execute("SELECT COUNT(*) FROM draws").fetchone()[0] + 1
        did = f"D{n}"
        _conn.execute(
            "INSERT INTO draws VALUES (?,?,?,?,?,?,NULL,?)",
            (did, loan_id, result["decision"], result["figures"]["requested"], result["figures"]["approved"],
             json.dumps(result), now()),
        )
        _conn.execute("DELETE FROM draws WHERE id IN (SELECT id FROM draws ORDER BY rowid LIMIT -1 OFFSET 300)")
        _conn.commit()
    return did


def get_draw(did: str) -> dict | None:
    with _lock:
        row = _conn.execute("SELECT result, released FROM draws WHERE id=?", (did,)).fetchone()
    return {"result": json.loads(row[0]), "released": row[1]} if row else None


def release(did: str, action: str, amount: int, reason: str) -> bool:
    with _lock:
        cur = _conn.execute("UPDATE draws SET released=? WHERE id=? AND released IS NULL", (amount, did))
        if cur.rowcount == 0:
            return False
        _conn.execute("INSERT INTO audit (draw_id, action, amount, reason, at) VALUES (?,?,?,?,?)",
                      (did, action, amount, reason, now()))
        _conn.commit()
    return True


def audit() -> list[dict]:
    with _lock:
        rows = _conn.execute("SELECT seq, draw_id, action, amount, reason, at FROM audit ORDER BY seq DESC LIMIT 50").fetchall()
    return [dict(zip(("seq", "draw_id", "action", "amount", "reason", "at"), r, strict=True)) for r in rows]
