from __future__ import annotations

import sqlite3
import time

MAX_ROWS = 200
MAX_SECONDS = 4.0
ALLOWED = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION, sqlite3.SQLITE_RECURSIVE}


class Rejected(Exception):
    pass


def _authorizer(action, *_):
    return sqlite3.SQLITE_OK if action in ALLOWED else sqlite3.SQLITE_DENY


def run_select(db: sqlite3.Connection, sql: str) -> dict:
    text = sql.strip().rstrip(";")
    if not text or ";" in text:
        raise Rejected("one statement only")
    if not text.lower().startswith(("select", "with")):
        raise Rejected("only SELECT / WITH queries are allowed")
    deadline = time.perf_counter() + MAX_SECONDS
    db.set_authorizer(_authorizer)
    db.set_progress_handler(lambda: 1 if time.perf_counter() > deadline else 0, 20000)
    started = time.perf_counter()
    try:
        cur = db.execute(text)
        cols = [c[0] for c in cur.description or []]
        rows = cur.fetchmany(MAX_ROWS + 1)
    except sqlite3.OperationalError as e:
        msg = f"query stopped after {MAX_SECONDS:.0f} s: add a filter" if "interrupted" in str(e) else str(e)
        raise Rejected(msg) from e
    except sqlite3.DatabaseError as e:
        raise Rejected(str(e)) from e
    finally:
        db.set_progress_handler(None, 0)
        db.set_authorizer(None)
    return {"columns": cols, "rows": [list(r) for r in rows[:MAX_ROWS]], "truncated": len(rows) > MAX_ROWS,
            "ms": round((time.perf_counter() - started) * 1000)}
