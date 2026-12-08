"""Ledger and audit log. Portable SQL (BIGINT cents, TEXT) so the same statements run on Postgres;
this demo keeps it in an in-memory SQLite database that is rebuilt on start."""

import json
import sqlite3
import threading
from datetime import UTC, datetime

from .data import INVOICES

DDL = """
CREATE TABLE invoices (id TEXT PRIMARY KEY, customer TEXT NOT NULL, date TEXT NOT NULL, job TEXT NOT NULL,
  description TEXT NOT NULL, po TEXT NOT NULL, amount BIGINT NOT NULL, balance BIGINT NOT NULL);
CREATE TABLE payments (id TEXT PRIMARY KEY, payer TEXT NOT NULL, amount BIGINT NOT NULL, date TEXT NOT NULL,
  method TEXT NOT NULL, text TEXT NOT NULL, proposal TEXT NOT NULL, status TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE applications (seq INTEGER PRIMARY KEY AUTOINCREMENT, payment_id TEXT NOT NULL, invoice_id TEXT NOT NULL,
  cash BIGINT NOT NULL, discount BIGINT NOT NULL);
CREATE TABLE audit (seq INTEGER PRIMARY KEY AUTOINCREMENT, payment_id TEXT NOT NULL, actor TEXT NOT NULL,
  action TEXT NOT NULL, detail TEXT NOT NULL, at TEXT NOT NULL);
"""

_lock = threading.RLock()
_conn: sqlite3.Connection


def now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S")


def reset() -> None:
    global _conn
    with _lock:
        _conn = sqlite3.connect(":memory:", check_same_thread=False)
        _conn.executescript(DDL)
        _conn.executemany("INSERT INTO invoices VALUES (?,?,?,?,?,?,?,?)", [(*i, i[6]) for i in INVOICES])
        _conn.commit()


reset()


def invoices() -> list[dict]:
    with _lock:
        rows = _conn.execute("SELECT id, customer, date, job, description, po, amount, balance FROM invoices ORDER BY id").fetchall()
    return [dict(zip(("id", "customer", "date", "job", "description", "po", "amount", "balance"), r, strict=True)) for r in rows]


def save_payment(pay: dict, proposal: dict) -> str:
    with _lock:
        pid = f"P{_conn.execute('SELECT COUNT(*) FROM payments').fetchone()[0] + 1}"
        _conn.execute("INSERT INTO payments VALUES (?,?,?,?,?,?,?,?,?)",
                      (pid, pay["payer"], pay["amount"], pay["date"], pay["method"], pay["text"], json.dumps(proposal), "PENDING", now()))
        _conn.execute("DELETE FROM payments WHERE id IN (SELECT id FROM payments ORDER BY rowid LIMIT -1 OFFSET 200)")
        _conn.commit()
    return pid


def get_payment(pid: str) -> dict | None:
    with _lock:
        r = _conn.execute("SELECT id, payer, amount, date, method, text, proposal, status FROM payments WHERE id=?", (pid,)).fetchone()
    if not r:
        return None
    return {"id": r[0], "payer": r[1], "amount": r[2], "date": r[3], "method": r[4], "text": r[5], "proposal": json.loads(r[6]), "status": r[7]}


def post(pid: str, lines: list[dict], actor: str, action: str, detail: str) -> bool:
    """Applies lines atomically; False if the payment is not pending or an invoice would go negative."""
    with _lock:
        if _conn.execute("UPDATE payments SET status='POSTED' WHERE id=? AND status='PENDING'", (pid,)).rowcount == 0:
            return False
        for ln in lines:
            cur = _conn.execute("UPDATE invoices SET balance = balance - ? WHERE id=? AND balance >= ?",
                                (ln["apply"] + ln["discount"], ln["invoice"], ln["apply"] + ln["discount"]))
            if cur.rowcount == 0:
                _conn.rollback()
                return False
            _conn.execute("INSERT INTO applications (payment_id, invoice_id, cash, discount) VALUES (?,?,?,?)",
                          (pid, ln["invoice"], ln["apply"], ln["discount"]))
        _conn.execute("INSERT INTO audit (payment_id, actor, action, detail, at) VALUES (?,?,?,?,?)", (pid, actor, action, detail, now()))
        _conn.commit()
    return True


def reject(pid: str, actor: str, detail: str) -> bool:
    with _lock:
        if _conn.execute("UPDATE payments SET status='REJECTED' WHERE id=? AND status='PENDING'", (pid,)).rowcount == 0:
            return False
        _conn.execute("INSERT INTO audit (payment_id, actor, action, detail, at) VALUES (?,?,?,?,?)", (pid, actor, "reject", detail, now()))
        _conn.commit()
    return True


def queue() -> list[dict]:
    with _lock:
        ids = [r[0] for r in _conn.execute("SELECT id FROM payments WHERE status='PENDING' ORDER BY rowid").fetchall()]
    return [p for p in (get_payment(i) for i in ids) if p]


def audit() -> list[dict]:
    with _lock:
        rows = _conn.execute("SELECT seq, payment_id, actor, action, detail, at FROM audit ORDER BY seq DESC LIMIT 50").fetchall()
    return [dict(zip(("seq", "payment_id", "actor", "action", "detail", "at"), r, strict=True)) for r in rows]
