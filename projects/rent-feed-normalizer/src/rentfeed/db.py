import hashlib
import json
import sqlite3
import threading

SCHEMA = """
CREATE TABLE IF NOT EXISTS properties (code TEXT PRIMARY KEY, name TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS units (
  property TEXT NOT NULL REFERENCES properties(code), unit TEXT NOT NULL,
  bedrooms INTEGER NOT NULL, rent_cents INTEGER NOT NULL CHECK (rent_cents > 0),
  status TEXT NOT NULL CHECK (status IN ('occupied','vacant','notice')),
  as_of TEXT NOT NULL, source TEXT NOT NULL, row_hash TEXT NOT NULL,
  PRIMARY KEY (property, unit));
CREATE TABLE IF NOT EXISTS runs (
  id INTEGER PRIMARY KEY AUTOINCREMENT, feed TEXT NOT NULL, read INTEGER, inserted INTEGER,
  updated INTEGER, unchanged INTEGER, stale INTEGER, rejected INTEGER);
CREATE TABLE IF NOT EXISTS rejects (
  id INTEGER PRIMARY KEY AUTOINCREMENT, run_id INTEGER NOT NULL, feed TEXT NOT NULL,
  line INTEGER, code TEXT NOT NULL, detail TEXT NOT NULL, raw TEXT NOT NULL);
"""
INDEX = "CREATE INDEX IF NOT EXISTS idx_units_status_rent ON units(status, rent_cents)"


class Store:
    def __init__(self, path: str = ":memory:"):
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.lock = threading.RLock()
        self.conn.executescript(SCHEMA)
        from .feeds import PROPS

        self.conn.executemany("INSERT OR IGNORE INTO properties VALUES (?,?)", PROPS.items())
        self.conn.commit()

    def q(self, sql: str, args=()):
        with self.lock:
            return [dict(r) for r in self.conn.execute(sql, args).fetchall()]


def row_hash(n: dict) -> str:
    return hashlib.sha256(json.dumps(n, sort_keys=True).encode()).hexdigest()[:16]
