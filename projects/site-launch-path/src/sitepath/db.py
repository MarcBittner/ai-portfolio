import hashlib
import os
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

from .plan import SITES, TASKS

SCHEMA = Path(__file__).with_name("schema.sql").read_text()


def connect() -> psycopg.Connection:
    return psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row)


def digest(prev: str, site_id: int, actor: str, action: str, at: datetime) -> str:
    text = "|".join([prev, str(site_id), actor, action, at.astimezone(UTC).isoformat()])
    return hashlib.sha256(text.encode()).hexdigest()


def record(c, site_id: int, actor: str, action: str) -> None:
    # One writer at a time, so two entries cannot chain from the same predecessor.
    c.execute("SELECT pg_advisory_xact_lock(1)")
    last = c.execute("SELECT hash FROM audit ORDER BY id DESC LIMIT 1").fetchone()
    prev = last["hash"] if last else ""
    at = datetime.now(UTC)
    c.execute("INSERT INTO audit (site_id, actor, action, at, prev, hash) VALUES (%s,%s,%s,%s,%s,%s)",
              (site_id, actor, action, at, prev, digest(prev, site_id, actor, action, at)))


def intact(c) -> bool:
    prev = ""
    for r in c.execute("SELECT * FROM audit ORDER BY id").fetchall():
        if r["prev"] != prev or r["hash"] != digest(prev, r["site_id"], r["actor"], r["action"], r["at"]):
            return False
        prev = r["hash"]
    return True


def reset(today: date | None = None) -> None:
    today = today or date.today()
    with connect() as c:
        c.execute(SCHEMA)
        for code, name, market, target, done, expected, rejected in SITES:
            site = c.execute("INSERT INTO sites (code, name, market, target) VALUES (%s,%s,%s,%s) RETURNING id",
                             (code, name, market, today + timedelta(days=target))).fetchone()["id"]
            for key, *_ in TASKS:
                due = today + timedelta(days=expected[key]) if key in expected else None
                c.execute("INSERT INTO tasks (site_id, key, done, blocked, expected) VALUES (%s,%s,%s,%s,%s)",
                          (site, key, key in done, rejected.get(key), due))
            record(c, site, "system", f"{code} loaded from the sample plan")
