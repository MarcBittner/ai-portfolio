from __future__ import annotations

import sqlite3

from .sources import COMPANIES

EVENTS = 300_000
SCHEMA = """
CREATE TABLE IF NOT EXISTS contacts (source TEXT NOT NULL, ext_id TEXT NOT NULL, email TEXT NOT NULL, name TEXT, company TEXT,
  modified INTEGER, PRIMARY KEY (source, ext_id));
CREATE INDEX IF NOT EXISTS contacts_email ON contacts(email);
CREATE TABLE IF NOT EXISTS sync_state (source TEXT PRIMARY KEY, watermark INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS sync_runs (id INTEGER PRIMARY KEY AUTOINCREMENT, source TEXT, mode TEXT, pages INTEGER, fetched INTEGER,
  upserted INTEGER, duplicates INTEGER, rejected INTEGER, retries INTEGER, seconds REAL);
"""


def build(path: str) -> None:
    db = sqlite3.connect(path)
    db.executescript(SCHEMA)
    db.executescript(
        f"""
        CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY, email TEXT NOT NULL, day TEXT NOT NULL, kind TEXT NOT NULL, seats INTEGER NOT NULL);
        CREATE INDEX IF NOT EXISTS events_email ON events(email);
        WITH RECURSIVE n(i) AS (SELECT 0 UNION ALL SELECT i + 1 FROM n WHERE i < {EVENTS - 1})
        INSERT INTO events(email, day, kind, seats)
        SELECT 'user' || ((i * 2654435761) % 3000) || '@acct' || (((i * 2654435761) % 3000) % {COMPANIES}) || '.example',
               date('2026-01-01', '+' || (i % 330) || ' days'),
               CASE (i * 31) % 5 WHEN 0 THEN 'login' WHEN 1 THEN 'export' WHEN 2 THEN 'api_call' WHEN 3 THEN 'search' ELSE 'invite' END,
               1 + (i % 7)
        FROM n;
        """
    )
    db.commit()
    db.close()
