"""Read-only SQL over the normalized tables. The model may write the query; this module decides if it runs."""

import re
import sqlite3

from .ingest import Room

SCHEMA = {
    "billing": ["customer", "segment", "month", "mrr"],
    "customers": ["customer", "segment"],
    "pnl": ["line", "quarter", "amount"],
    "ar": ["invoice", "customer", "days_past_due", "amount"],
}
DDL = "\n".join(f"{t}({', '.join(c)})" for t, c in SCHEMA.items())
BANNED = re.compile(r"\b(insert|update|delete|drop|alter|create|attach|detach|pragma|replace|vacuum|load_extension)\b", re.I)
MAX_ROWS = 40


class SqlRejected(Exception):
    pass


def build(room: Room) -> sqlite3.Connection:
    db = sqlite3.connect(":memory:", check_same_thread=False)
    for t, cols in SCHEMA.items():
        db.execute(f"CREATE TABLE {t} ({', '.join(cols)})")
    db.executemany("INSERT INTO billing VALUES (?,?,?,?)",
                   [(r["customer"], r["segment"], r["month"], r["mrr"]) for r in room.billing])
    db.executemany("INSERT INTO customers VALUES (?,?)", [(a["customer"], a["segment"]) for a in room.accounts])
    db.executemany("INSERT INTO pnl VALUES (?,?,?)", [(r["line"], r["quarter"], r["amount"]) for r in room.pnl])
    db.executemany("INSERT INTO ar VALUES (?,?,?,?)",
                   [(r["invoice"], r["customer"], r["days"], r["amount"]) for r in room.ar])
    return db


def _authorizer(action, arg1, arg2, dbname, source):
    ok = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_FUNCTION, sqlite3.SQLITE_READ, sqlite3.SQLITE_RECURSIVE}
    if action == sqlite3.SQLITE_READ and arg1 not in SCHEMA:
        return sqlite3.SQLITE_DENY
    return sqlite3.SQLITE_OK if action in ok else sqlite3.SQLITE_DENY


def validate(sql: str) -> str:
    q = sql.strip().rstrip(";").strip()
    if not q:
        raise SqlRejected("empty query")
    if ";" in q:
        raise SqlRejected("one statement only")
    if not re.match(r"(select|with)\b", q, re.I):
        raise SqlRejected("only SELECT queries run")
    if BANNED.search(q):
        raise SqlRejected("write or admin keyword found")
    if "--" in q or "/*" in q:
        raise SqlRejected("comments are not allowed")
    return q


def run(room: Room, sql: str) -> dict:
    q = validate(sql)
    db = build(room)
    db.set_authorizer(_authorizer)
    try:
        cur = db.execute(q)
        rows = cur.fetchmany(MAX_ROWS + 1)
    except sqlite3.DatabaseError as e:
        raise SqlRejected(f"query refused: {e}") from e
    cols = [d[0] for d in cur.description]
    return {"sql": q, "columns": cols, "rows": [list(r) for r in rows[:MAX_ROWS]], "truncated": len(rows) > MAX_ROWS}
