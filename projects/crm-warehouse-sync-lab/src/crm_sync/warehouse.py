"""SQLite stands in for the warehouse; the SQL is plain ANSI that ports to Snowflake."""
from __future__ import annotations

import re
import sqlite3
import time

SCHEMA = """
CREATE TABLE accounts(account_id INTEGER PRIMARY KEY, domain TEXT UNIQUE, name TEXT);
CREATE TABLE deals(
  source TEXT, source_id TEXT, account_id INTEGER, name TEXT, stage TEXT, amount REAL, close_date TEXT,
  modified INTEGER, PRIMARY KEY(source, source_id));
CREATE TABLE sync_state(source TEXT PRIMARY KEY, watermark INTEGER, last_run INTEGER);
CREATE TABLE sync_log(run INTEGER, source TEXT, pages INTEGER, fetched INTEGER, inserted INTEGER, updated INTEGER,
  rejected INTEGER, throttled INTEGER);
CREATE TABLE activity(id INTEGER PRIMARY KEY, account_id INTEGER, kind TEXT, day TEXT, seconds INTEGER);
"""
ACTIVITY_ROWS = 300_000
KINDS = "('call','email','meeting','note','demo')"
BLOCKED = re.compile(r"\b(insert|update|delete|drop|alter|attach|pragma|create|replace|vacuum|detach)\b", re.I)

CANNED = {
    "Pipeline by source and stage": "SELECT source, stage, COUNT(*) AS deals, ROUND(SUM(COALESCE(amount,0))) AS value\nFROM deals GROUP BY source, stage ORDER BY source, value DESC",
    "Accounts in both CRMs": "SELECT a.name, a.domain, SUM(d.source='salesforce') AS sf_deals, SUM(d.source='hubspot') AS hs_deals\nFROM accounts a JOIN deals d USING(account_id)\nGROUP BY a.account_id HAVING sf_deals > 0 AND hs_deals > 0 ORDER BY sf_deals + hs_deals DESC LIMIT 10",
    "Touches per open deal, 300k activity rows": "SELECT a.name, o.open_deals, t.touches, t.hours\nFROM accounts a\nJOIN (SELECT account_id, COUNT(*) AS open_deals FROM deals WHERE stage NOT IN ('closed_won','closed_lost') GROUP BY 1) o USING(account_id)\nJOIN (SELECT account_id, COUNT(*) AS touches, ROUND(SUM(seconds)/3600.0,1) AS hours FROM activity GROUP BY 1) t USING(account_id)\nORDER BY t.touches DESC LIMIT 8",
    "Monthly activity trend (window)": "SELECT month, touches, touches - LAG(touches) OVER (ORDER BY month) AS change\nFROM (SELECT substr(day,1,7) AS month, COUNT(*) AS touches FROM activity GROUP BY 1) ORDER BY month",
    "Open deals by last touch": "SELECT d.source, d.name, d.stage, x.last_touch\nFROM deals d JOIN (SELECT account_id, MAX(day) AS last_touch FROM activity GROUP BY 1) x ON x.account_id=d.account_id\nWHERE d.stage NOT IN ('closed_won','closed_lost')\nORDER BY x.last_touch, d.name LIMIT 10",
}


def connect() -> sqlite3.Connection:
    db = sqlite3.connect(":memory:", check_same_thread=False)
    db.executescript(SCHEMA)
    db.execute(
        f"""WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i+1 FROM n WHERE i < {ACTIVITY_ROWS})
        INSERT INTO activity SELECT i, 1 + (i * 7919) % 24, (SELECT value FROM json_each('["call","email","meeting","note","demo"]') WHERE key = i % 5),
        date('2026-01-01', '+' || ((i * 31) % 355) || ' days'), 60 + (i * 13) % 3000 FROM n"""
    )
    db.commit()
    return db


def run_select(db: sqlite3.Connection, sql: str, cap: int = 200, budget_s: float = 4.0) -> dict:
    stmt = sql.strip().rstrip(";")
    if not stmt or ";" in stmt:
        raise ValueError("one statement only")
    if not re.match(r"(select|with)\b", stmt, re.I) or BLOCKED.search(stmt):
        raise ValueError("read-only console: SELECT or WITH only")
    t0 = time.perf_counter()
    db.execute("PRAGMA query_only=1")
    db.set_progress_handler(lambda: 1 if time.perf_counter() - t0 > budget_s else 0, 20_000)
    try:
        cur = db.execute(stmt)
        cols = [c[0] for c in cur.description]
        rows = cur.fetchmany(cap + 1)
    except sqlite3.OperationalError as e:
        raise ValueError(f"query rejected: {e}") from e
    finally:
        db.set_progress_handler(None, 0)
    return {"columns": cols, "rows": [list(r) for r in rows[:cap]], "truncated": len(rows) > cap, "ms": round((time.perf_counter() - t0) * 1000, 1)}
