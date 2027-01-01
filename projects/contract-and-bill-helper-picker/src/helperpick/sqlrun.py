"""Runs a model-written query on a read-only copy of the bill. SQLite's authorizer allows reading one table, nothing else."""

import os
import sqlite3
import tempfile
import time
from functools import lru_cache
from pathlib import Path

from . import bill

ROW_LIMIT = 60
SECONDS = 1.0
FUNCTIONS = frozenset("abs avg coalesce count date group_concat ifnull iif length like lower max min nullif round strftime substr sum total upper".split())  # noqa: SIM905


class Refused(Exception):
    pass


@lru_cache(maxsize=1)
def database():
    # One fixed name, so a killed process leaves no pile of copies behind.
    path = Path(tempfile.gettempdir()) / "helperpick-bill.db"
    part = path.with_suffix(f".{os.getpid()}")
    part.unlink(missing_ok=True)
    with sqlite3.connect(part) as db:
        numbers = {"BilledCost", "EffectiveCost", "ListCost", "ContractedCost"}
        columns = ", ".join(c + (" REAL" if c in numbers else " TEXT") for c in bill.COLUMNS)
        db.execute(f"CREATE TABLE charges ({columns})")
        db.executemany(f"INSERT INTO charges VALUES ({', '.join('?' * len(bill.COLUMNS))})", [[r[c] for c in bill.COLUMNS] for r in bill.rows()])
        db.execute("CREATE TABLE secrets (note TEXT)")
    db.close()
    os.replace(part, path)
    return path


def allow(action, first, second, *_):
    if action == sqlite3.SQLITE_SELECT:
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_READ and first == "charges":
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_FUNCTION and second.lower() in FUNCTIONS:
        return sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY


def run(sql):
    db = sqlite3.connect(f"file:{database()}?mode=ro", uri=True)
    try:
        db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 100_000)
        db.set_authorizer(allow)
        until = time.monotonic() + SECONDS
        db.set_progress_handler(lambda: time.monotonic() > until, 1000)
        cursor = db.execute(sql)
        if cursor.description is None:
            raise Refused("not a query that returns rows")
        rows = cursor.fetchmany(ROW_LIMIT + 1)
        if len(rows) > ROW_LIMIT:
            raise Refused(f"more than {ROW_LIMIT} rows")
        return {"columns": [d[0] for d in cursor.description], "rows": [list(r) for r in rows]}
    except (sqlite3.Error, sqlite3.Warning) as error:
        if "interrupted" in str(error):
            raise Refused("ran past its time limit") from error
        raise Refused(str(error)) from error
    finally:
        db.close()
