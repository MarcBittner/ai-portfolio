"""Read-only SQL: SQLite's authorizer allows SELECT, column reads and plain functions
only, so INSERT/DROP/PRAGMA/ATTACH are refused by the engine and not by string matching."""

import sqlite3
import time

MAX_ROWS = 50
MAX_SECONDS = 1.0
_ALLOWED = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION}


class SqlRefused(Exception):
    pass


def _authorizer(action, *_):
    return sqlite3.SQLITE_OK if action in _ALLOWED else sqlite3.SQLITE_DENY


def run_select(db: sqlite3.Connection, sql: str) -> dict:
    text = sql.strip().rstrip(";").strip()
    if not text or ";" in text:
        raise SqlRefused("exactly one statement is allowed")
    if not text.lower().startswith(("select", "with")):
        raise SqlRefused("only SELECT statements are allowed")
    deadline = time.monotonic() + MAX_SECONDS
    db.set_authorizer(_authorizer)
    db.set_progress_handler(lambda: 1 if time.monotonic() > deadline else 0, 10000)
    try:
        cur = db.execute(text)
        rows = cur.fetchmany(MAX_ROWS + 1)
        cols = [d[0] for d in cur.description or []]
    except sqlite3.DatabaseError as exc:
        raise SqlRefused(f"refused by the database: {exc}") from exc
    finally:
        db.set_authorizer(None)
        db.set_progress_handler(None, 0)
    return {"columns": cols, "rows": [list(r) for r in rows[:MAX_ROWS]],
            "row_count": min(len(rows), MAX_ROWS), "truncated": len(rows) > MAX_ROWS}
