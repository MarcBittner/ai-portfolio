"""Supplier quality feed. The other system resends, reorders, times out and sends junk."""
import json
import sqlite3
from collections.abc import Callable

from . import ledger

MAX_ATTEMPTS = 3

# What the simulated supplier system delivers, in order.
DELIVERIES = [
    {"msg_id": "SQ-201", "lot": "TB-5541", "version": 2, "status": "accepted", "cert": "COC-5541"},
    {"msg_id": "SQ-150", "lot": "FS-881", "version": 2, "status": "accepted", "cert": "COC-0881"},
    {"msg_id": "SQ-188", "lot": "BB-2210", "version": 1, "status": "awaiting_cert", "cert": None},
    {"msg_id": "SQ-203", "lot": None, "version": 1, "status": "accepted", "cert": "COC-????"},
]


def supplier_fetch(msg: dict, attempt: int) -> str:
    """Stands in for downloading the certificate. The first download of SQ-201 times out."""
    if msg["msg_id"] == "SQ-201" and attempt == 1:
        raise TimeoutError("supplier certificate service timed out")
    return msg["cert"]


Fetch = Callable[[dict, int], str]


def receive(c: sqlite3.Connection, msg: dict, fetch: Fetch = supplier_fetch) -> str:
    msg_id = msg["msg_id"]
    if c.execute("SELECT 1 FROM inbox WHERE msg_id=?", (msg_id,)).fetchone():
        ledger.append(c, "supplier-feed", "duplicate_ignored", msg_id=msg_id)
        return "duplicate"
    c.execute("INSERT INTO inbox (msg_id, payload, status) VALUES (?,?, 'new')", (msg_id, json.dumps(msg)))
    return process(c, msg_id, fetch)


def process(c: sqlite3.Connection, msg_id: str, fetch: Fetch = supplier_fetch) -> str:
    row = c.execute("SELECT * FROM inbox WHERE msg_id=?", (msg_id,)).fetchone()
    msg, attempt = json.loads(row["payload"]), row["attempts"] + 1

    def done(status: str, note: str) -> str:
        c.execute("UPDATE inbox SET status=?, attempts=?, note=? WHERE msg_id=?", (status, attempt, note, msg_id))
        ledger.append(c, "supplier-feed", f"message_{status}", msg_id=msg_id, lot=msg.get("lot"), note=note)
        return status

    lot = c.execute("SELECT * FROM lots WHERE lot=?", (msg.get("lot"),)).fetchone()
    if not lot:
        return done("dead_letter", "No lot number we hold. Needs a person.")
    if msg["version"] <= lot["version"]:
        return done("stale", f"Version {msg['version']} is not newer than the {lot['version']} on file. Ignored.")
    try:
        cert = fetch(msg, attempt)
    except TimeoutError as e:
        if attempt >= MAX_ATTEMPTS:
            return done("dead_letter", f"{e}, {attempt} times. Needs a person.")
        return done("retry", f"{e}. Lot unchanged, will retry.")
    if lot["status"] == "quarantined":
        return done("held", "Lot is quarantined here. The feed cannot lift a quarantine.")
    status = msg["status"] if cert else "awaiting_cert"
    c.execute("UPDATE lots SET status=?, cert=?, version=? WHERE lot=?", (status, cert, msg["version"], lot["lot"]))
    return done("applied", f"Lot {lot['lot']} is now {status.replace('_', ' ')}.")


def deliver_next(c: sqlite3.Connection) -> str | None:
    sent = c.execute("SELECT COUNT(*) n FROM events WHERE action='delivery'").fetchone()["n"]
    if sent >= len(DELIVERIES):
        return None
    ledger.append(c, "supplier-feed", "delivery", msg_id=DELIVERIES[sent]["msg_id"])
    return receive(c, DELIVERIES[sent])


def retry_failed(c: sqlite3.Connection, fetch: Fetch = supplier_fetch) -> int:
    ids = [r["msg_id"] for r in c.execute("SELECT msg_id FROM inbox WHERE status='retry'").fetchall()]
    for msg_id in ids:
        process(c, msg_id, fetch)
    return len(ids)
