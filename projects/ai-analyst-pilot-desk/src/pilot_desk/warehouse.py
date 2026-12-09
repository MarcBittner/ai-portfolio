"""Synthetic warehouse for a fictional distributor. Deterministic: same rows on every start."""
from __future__ import annotations

import random
import sqlite3
import threading

REGIONS = ["West", "Central", "East"]
SEGMENTS = ["Contractor", "Retailer", "Municipal"]
CATEGORIES = ["Fasteners", "Electrical", "Plumbing", "Safety"]
CHANNELS = ["web", "branch", "phone"]
PII_COLUMNS = {"contact_email", "contact_name"}

_LOCK = threading.Lock()
_DB: sqlite3.Connection | None = None


def _build() -> sqlite3.Connection:
    rnd = random.Random(7)
    db = sqlite3.connect(":memory:", check_same_thread=False)
    db.executescript(
        "create table customers(customer_id integer primary key, region text, segment text,"
        " contact_name text, contact_email text);"
        "create table orders(order_id integer primary key, customer_id integer, order_date text, category text,"
        " channel text, amount_usd real, status text);"
    )
    for c in range(1, 121):
        db.execute("insert into customers values(?,?,?,?,?)",
                   (c, rnd.choice(REGIONS), rnd.choice(SEGMENTS), f"Contact {c}", f"contact{c}@example.com"))
    for o in range(1, 3001):
        db.execute("insert into orders values(?,?,?,?,?,?,?)",
                   (o, rnd.randint(1, 120), f"2026-{rnd.randint(1, 9):02d}-{rnd.randint(1, 28):02d}",
                    rnd.choice(CATEGORIES), rnd.choice(CHANNELS), round(rnd.lognormvariate(5.6, 0.8), 2),
                    "returned" if rnd.random() < 0.06 else "complete"))
    db.commit()
    return db


def _db() -> sqlite3.Connection:
    global _DB
    if _DB is None:
        _DB = _build()
    return _DB


def run(sql: str, params: tuple = ()) -> tuple[list[str], list[list]]:
    with _LOCK:
        cur = _db().execute(sql, params)
        return [d[0] for d in cur.description], [list(r) for r in cur.fetchmany(50)]


def _authorize(action, arg1, arg2, _db_name, _trigger):
    if action == sqlite3.SQLITE_READ:
        return sqlite3.SQLITE_DENY if arg2 in PII_COLUMNS else sqlite3.SQLITE_OK
    if action in (sqlite3.SQLITE_SELECT, sqlite3.SQLITE_FUNCTION):
        return sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY


def run_untrusted(sql: str) -> tuple[list[str], list[list]]:
    """Run model-written SQL: one statement, reads only, no contact columns, bounded work."""
    with _LOCK:
        db = _db()
        ticks = [0]

        def budget() -> int:
            ticks[0] += 1
            return int(ticks[0] > 200)

        db.set_authorizer(_authorize)
        db.set_progress_handler(budget, 10_000)
        try:
            cur = db.execute(sql)
            if cur.description is None:
                raise sqlite3.DatabaseError("not a query")
            return [d[0] for d in cur.description], [list(r) for r in cur.fetchmany(20)]
        finally:
            db.set_authorizer(None)
            db.set_progress_handler(None, 0)
