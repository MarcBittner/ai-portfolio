"""SQLite run store. Every table is scoped by tenant; the cms table is the side-effect ledger."""

import json
import os
import sqlite3
import threading
import time
from contextlib import contextmanager

DB_PATH = os.environ.get("PIPELINE_DB", "/tmp/pipeline.db")
_lock = threading.RLock()
_ready: set[str] = set()

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
  id INTEGER PRIMARY KEY AUTOINCREMENT, tenant TEXT NOT NULL, scenario TEXT, task TEXT NOT NULL,
  topic TEXT NOT NULL, status TEXT NOT NULL, plan TEXT, plan_source TEXT, prompt TEXT NOT NULL,
  live INTEGER NOT NULL, crash_after TEXT, crashed INTEGER NOT NULL DEFAULT 0,
  state TEXT NOT NULL DEFAULT '{}', note TEXT, created REAL NOT NULL, schedule_id INTEGER);
CREATE TABLE IF NOT EXISTS steps (
  run_id INTEGER NOT NULL, idx INTEGER NOT NULL, tool TEXT NOT NULL, args TEXT, status TEXT NOT NULL,
  result TEXT, note TEXT, ms REAL, PRIMARY KEY (run_id, idx));
CREATE TABLE IF NOT EXISTS actions (
  id INTEGER PRIMARY KEY AUTOINCREMENT, tenant TEXT NOT NULL, run_id INTEGER NOT NULL, idx INTEGER NOT NULL,
  tool TEXT NOT NULL, args TEXT NOT NULL, status TEXT NOT NULL, created REAL NOT NULL, decided REAL);
CREATE TABLE IF NOT EXISTS cms (
  id INTEGER PRIMARY KEY AUTOINCREMENT, tenant TEXT NOT NULL, idem TEXT NOT NULL UNIQUE,
  kind TEXT NOT NULL, slug TEXT NOT NULL, title TEXT NOT NULL, body TEXT NOT NULL, run_id INTEGER,
  created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS schedules (
  id INTEGER PRIMARY KEY AUTOINCREMENT, tenant TEXT NOT NULL, idem TEXT NOT NULL UNIQUE,
  weekday TEXT NOT NULL, week INTEGER NOT NULL DEFAULT 0, live INTEGER NOT NULL, created REAL NOT NULL);
"""


@contextmanager
def db():
    with _lock:
        conn = sqlite3.connect(DB_PATH, timeout=10)
        conn.row_factory = sqlite3.Row
        try:
            if DB_PATH not in _ready:
                conn.executescript(SCHEMA)
                _ready.add(DB_PATH)
            yield conn
            conn.commit()
        finally:
            conn.close()


def one(sql: str, *params):
    with db() as c:
        row = c.execute(sql, params).fetchone()
        return dict(row) if row else None


def many(sql: str, *params) -> list[dict]:
    with db() as c:
        return [dict(r) for r in c.execute(sql, params).fetchall()]


def run_sql(sql: str, *params) -> int:
    with db() as c:
        return c.execute(sql, params).lastrowid or 0


def now() -> float:
    return time.time()


def dumps(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"))


def reset_tenant(tenant: str) -> None:
    with db() as c:
        c.execute("DELETE FROM steps WHERE run_id IN (SELECT id FROM runs WHERE tenant=?)", (tenant,))
        for table in ("actions", "cms", "schedules", "runs"):
            c.execute(f"DELETE FROM {table} WHERE tenant=?", (tenant,))  # noqa: S608 - fixed names


def prune(max_runs_per_tenant: int = 60) -> None:
    with db() as c:
        c.execute(
            "DELETE FROM steps WHERE run_id IN (SELECT id FROM runs WHERE created < ?)",
            (now() - 6 * 3600,),
        )
        c.execute("DELETE FROM runs WHERE created < ?", (now() - 6 * 3600,))
        c.execute("DELETE FROM actions WHERE created < ?", (now() - 6 * 3600,))
        c.execute("DELETE FROM cms WHERE created < ?", (now() - 6 * 3600,))
        c.execute("DELETE FROM schedules WHERE created < ?", (now() - 6 * 3600,))
