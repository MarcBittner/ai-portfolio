"""Synthetic member data in SQLite. SQLite stands in for Postgres so a proposal can be run
and its plan inspected; the DDL a person approves is emitted for Postgres separately."""

from __future__ import annotations

import random
import sqlite3
from datetime import datetime, timedelta

SCHEMA = """
CREATE TABLE members (id INTEGER PRIMARY KEY, coach_id INTEGER NOT NULL, plan TEXT NOT NULL);
CREATE TABLE habit_events (id INTEGER PRIMARY KEY, member_id INTEGER NOT NULL,
  occurred_at TEXT NOT NULL, kind TEXT NOT NULL, value REAL NOT NULL);
CREATE TABLE coach_messages (id INTEGER PRIMARY KEY, coach_id INTEGER NOT NULL,
  member_id INTEGER NOT NULL, sent_at TEXT NOT NULL, read_at TEXT, body TEXT NOT NULL);
"""
BASE_INDEXES: list[str] = []
KINDS = ["sleep_hours", "steps", "water_ml", "mood", "workout_min"]
START = datetime(2026, 9, 1)


def build(seed: int = 7, members: int = 400, events: int = 40_000,
          messages: int = 6_000) -> sqlite3.Connection:
    rnd = random.Random(seed)
    con = sqlite3.connect(":memory:", check_same_thread=False)
    con.executescript(SCHEMA)
    con.executemany("INSERT INTO members VALUES (?,?,?)",
                    [(i, 1 + i % 12, rnd.choice(["core", "plus"])) for i in range(1, members + 1)])

    def ts() -> str:
        return (START + timedelta(seconds=rnd.randrange(90 * 86400))).strftime("%Y-%m-%d %H:%M:%S")

    con.executemany("INSERT INTO habit_events VALUES (?,?,?,?,?)",
                    [(i, rnd.randrange(1, members + 1), ts(), rnd.choice(KINDS),
                      round(rnd.uniform(1, 100), 1)) for i in range(1, events + 1)])
    con.executemany("INSERT INTO coach_messages VALUES (?,?,?,?,?,?)",
                    [(i, 1 + rnd.randrange(12), rnd.randrange(1, members + 1), s,
                      None if rnd.random() < 0.12 else s, "msg") for i in range(1, messages + 1)
                     for s in [ts()]])
    for stmt in BASE_INDEXES:
        con.execute(stmt)
    con.commit()
    return con


def copy(con: sqlite3.Connection) -> sqlite3.Connection:
    dst = sqlite3.connect(":memory:", check_same_thread=False)
    con.backup(dst)
    return dst


def columns(con: sqlite3.Connection, table: str) -> list[str]:
    return [r[1] for r in con.execute(f"PRAGMA table_info({table})")]


def tables(con: sqlite3.Connection) -> dict[str, list[str]]:
    names = [r[0] for r in con.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
    return {n: columns(con, n) for n in names}
