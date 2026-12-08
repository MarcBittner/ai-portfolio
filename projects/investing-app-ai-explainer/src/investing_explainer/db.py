"""Schema and deterministic seed. Money is integer cents; time is fixed so runs reproduce."""

from __future__ import annotations

import random
import sqlite3
from datetime import date, datetime, timedelta

NOW = datetime(2026, 12, 1, 9, 0, 0)

SCHEMA = """
CREATE TABLE users (
  id INTEGER PRIMARY KEY, name TEXT NOT NULL, api_token TEXT NOT NULL UNIQUE
);
CREATE TABLE bank_items (
  id INTEGER PRIMARY KEY,
  user_id INTEGER NOT NULL REFERENCES users(id),
  institution TEXT NOT NULL,
  access_token TEXT NOT NULL,
  provider_status TEXT NOT NULL,
  last_refreshed_at TEXT NOT NULL
);
CREATE TABLE transactions (
  id INTEGER PRIMARY KEY,
  user_id INTEGER NOT NULL REFERENCES users(id),
  item_id INTEGER REFERENCES bank_items(id),
  posted_on TEXT NOT NULL,
  kind TEXT NOT NULL CHECK (kind IN ('card_spend','transfer_in','buy','dividend','fee')),
  category TEXT NOT NULL,
  description TEXT NOT NULL,
  amount_cents INTEGER NOT NULL,
  roundup_cents INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX idx_txn_user_date ON transactions(user_id, posted_on);
CREATE TABLE explanations (
  id INTEGER PRIMARY KEY,
  user_id INTEGER NOT NULL REFERENCES users(id),
  month TEXT NOT NULL,
  source TEXT NOT NULL,
  label TEXT NOT NULL,
  text TEXT NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('active','rejected','superseded')),
  created_at TEXT NOT NULL
);
CREATE TABLE audit_log (
  id INTEGER PRIMARY KEY,
  user_id INTEGER NOT NULL,
  at TEXT NOT NULL,
  action TEXT NOT NULL,
  detail TEXT NOT NULL
);
"""

USERS = [(1, "Ana", "demo-ana"), (2, "Ben", "demo-ben")]

_SPEND = [
    ("groceries", "Grocery market", 3000, 9500),
    ("dining", "Neighbourhood cafe", 900, 4200),
    ("transport", "Transit pass", 1500, 6000),
    ("subscriptions", "Streaming service", 1199, 1999),
    ("shopping", "Online order", 2500, 14000),
]
_FUNDS = ["Total-market index fund", "Bond index fund", "Global equity index fund"]


def connect(path: str = ":memory:") -> sqlite3.Connection:
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA)
    conn.executemany("INSERT INTO users VALUES (?,?,?)", USERS)
    conn.executemany(
        "INSERT INTO bank_items VALUES (?,?,?,?,?,?)",
        [
            (1, 1, "First Harbor Bank", "access-sandbox-ana-checking-7f31", "good",
             (NOW - timedelta(hours=3)).isoformat()),
            (2, 1, "Lakeside Credit Union", "access-sandbox-ana-savings-02c9", "good",
             (NOW - timedelta(days=9)).isoformat()),
            (3, 2, "First Harbor Bank", "access-sandbox-ben-checking-a418", "good",
             (NOW - timedelta(hours=5)).isoformat()),
        ],
    )
    rng = random.Random(2026)
    rows = []
    for uid, item in ((1, 1), (2, 3)):
        for month in (9, 10, 11):
            first = date(2026, month, 1)
            rows.append((uid, item, first.replace(day=3), "transfer_in", "deposit",
                         "Bank transfer to investing", 25000 + 5000 * (uid - 1), 0))
            for _ in range(rng.randint(9, 12)):
                cat, desc, lo, hi = rng.choice(_SPEND)
                cents = rng.randrange(lo, hi, 7)
                rows.append((uid, item, first.replace(day=rng.randint(2, 27)), "card_spend",
                             cat, desc, -cents, (100 - cents % 100) % 100))
            rows.append((uid, item, first.replace(day=5), "buy", "investment",
                         _FUNDS[0], -20000, 0))
            rows.append((uid, item, first.replace(day=19), "buy", "investment",
                         _FUNDS[(month + uid) % 3], -4000 - 500 * month, 0))
            rows.append((uid, None, first.replace(day=15), "dividend", "income",
                         "Fund distribution", 180 + 35 * month + 40 * uid, 0))
            rows.append((uid, None, first.replace(day=28), "fee", "fees",
                         "Advisory fee", -(310 + 12 * month), 0))
    rows.sort(key=lambda r: (r[0], r[2]))
    conn.executemany(
        "INSERT INTO transactions (user_id,item_id,posted_on,kind,category,description,"
        "amount_cents,roundup_cents) VALUES (?,?,?,?,?,?,?,?)",
        [(r[0], r[1], r[2].isoformat(), r[3], r[4], r[5], r[6], r[7]) for r in rows],
    )
    conn.commit()


def audit(conn: sqlite3.Connection, user_id: int, action: str, detail: str) -> None:
    conn.execute(
        "INSERT INTO audit_log (user_id, at, action, detail) VALUES (?,?,?,?)",
        (user_id, datetime.now().isoformat(timespec="seconds"), action, detail),
    )
    conn.commit()
