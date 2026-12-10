"""A real SQLite database of invented trades. Query work is counted in SQLite VM steps, so it is repeatable."""

from __future__ import annotations

import random
import sqlite3
import threading

SYMBOLS = [f"{root}{month}7" for root in ("ZQA", "ZQB", "ZQC", "ZQD", "ZQE", "ZQF", "ZQG", "ZQH") for month in "FGHJKMNQUVXZ"]
PER_SYMBOL = 1000
STEP = 20
TIME_INDEX = "CREATE INDEX trades_instrument_ts ON trades (instrument_id, ts)"

_lock = threading.Lock()
_cache: dict[bool, sqlite3.Connection] = {}


def build(time_index: bool) -> sqlite3.Connection:
    rng = random.Random(7)
    con = sqlite3.connect(":memory:", check_same_thread=False)
    con.execute("CREATE TABLE instruments (id INTEGER PRIMARY KEY, symbol TEXT UNIQUE, tick_size REAL)")
    con.execute("CREATE TABLE trades (instrument_id INTEGER, ts INTEGER, price REAL, size INTEGER)")
    con.executemany("INSERT INTO instruments VALUES (?,?,?)", [(i, s, 0.25) for i, s in enumerate(SYMBOLS)])
    con.executemany("INSERT INTO trades VALUES (?,?,?,?)",
                    ((i, t * STEP, round(4000 + rng.random() * 50, 2), rng.randint(1, 40))
                     for t in range(PER_SYMBOL) for i in range(len(SYMBOLS))))
    if time_index:
        con.execute(TIME_INDEX)
    con.commit()
    return con


def shared(time_index: bool) -> sqlite3.Connection:
    with _lock:
        if time_index not in _cache:
            _cache[time_index] = build(time_index)
        return _cache[time_index]


def scratch(con: sqlite3.Connection) -> sqlite3.Connection:
    copy = sqlite3.connect(":memory:", check_same_thread=False)
    with _lock:
        con.backup(copy)
    return copy


def run(con: sqlite3.Connection, sql: str, params: tuple = ()) -> tuple[list[tuple], int]:
    """Returns the rows and the VM steps the query took, to the nearest 100."""
    ticks = 0

    def tick() -> int:
        nonlocal ticks
        ticks += 1
        return 0

    with _lock:
        con.set_progress_handler(tick, 100)
        try:
            rows = con.execute(sql, params).fetchall()
        finally:
            con.set_progress_handler(None, 0)
    return rows, ticks * 100


def plan(con: sqlite3.Connection, sql: str, params: tuple = ()) -> list[str]:
    with _lock:
        return [r[3] for r in con.execute("EXPLAIN QUERY PLAN " + sql, params).fetchall()]
