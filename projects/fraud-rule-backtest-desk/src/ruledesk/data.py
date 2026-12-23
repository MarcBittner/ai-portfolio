"""Invented payment activity with four planted schemes and look-alike honest accounts."""

from __future__ import annotations

import random
import sqlite3
from datetime import datetime, timedelta

START = datetime(2026, 9, 1)
DAYS = 60

SCHEMA = """
CREATE TABLE accounts (id TEXT PRIMARY KEY, segment TEXT NOT NULL, scheme TEXT);
CREATE TABLE txns (
  id TEXT PRIMARY KEY, account_id TEXT NOT NULL REFERENCES accounts(id), at INTEGER NOT NULL,
  kind TEXT NOT NULL, amount REAL NOT NULL, counterparty TEXT NOT NULL, device TEXT NOT NULL, new_device INTEGER NOT NULL);
CREATE INDEX txns_window ON txns (kind, account_id, at);
CREATE INDEX txns_device ON txns (device);
CREATE INDEX txns_counterparty ON txns (counterparty, kind);
"""


def build(db: sqlite3.Connection, seed: int = 7) -> None:
    rng = random.Random(seed)
    db.executescript(SCHEMA)
    rows: list[tuple] = []
    accounts: list[tuple] = []

    def account(segment: str, scheme: str | None) -> str:
        aid = f"AC-{1000 + len(accounts)}"
        accounts.append((aid, segment, scheme))
        return aid

    def txn(aid: str, when: datetime, kind: str, amount: float, party: str, device: str = "", new: int = 0) -> None:
        rows.append(
            (f"TX-{10000 + len(rows)}", aid, int((when - START).total_seconds()), kind, round(amount, 2), party,
             device or f"dev-{aid[3:]}", new)
        )

    def moment(first: int = 0, last: int = DAYS - 4) -> datetime:
        return START + timedelta(days=rng.randint(first, last), hours=rng.randint(7, 20), minutes=rng.randint(0, 59))

    for _ in range(320):
        a = account("personal", None)
        for _ in range(rng.randint(6, 16)):
            kind = rng.choice(["card", "card", "card", "deposit", "transfer_out"])
            amount = {"card": rng.uniform(4, 180), "deposit": rng.uniform(200, 3200),
                      "transfer_out": rng.uniform(30, 900)}[kind]
            txn(a, moment(), kind, amount, f"M-{rng.randint(1, 90)}")
        if rng.random() < 0.12:
            txn(a, moment(), "deposit", rng.uniform(10500, 24000), "payroll-bonus")
        if rng.random() < 0.08:
            txn(a, moment(), "transfer_out", rng.uniform(2500, 8000), f"M-{rng.randint(1, 90)}",
                f"dev-{a[3:]}-b", 1)

    # Honest look-alikes: cash businesses that bank large takings and hold on to them.
    for _ in range(14):
        a = account("cash business", None)
        first = moment(0, 30)
        for i in range(rng.randint(6, 10)):
            txn(a, first + timedelta(days=i * rng.choice([1, 2])), "deposit", rng.uniform(6200, 9900), "branch-cash")
        txn(a, first + timedelta(days=18), "transfer_out", rng.uniform(4000, 9000), "M-supplier")

    for n in range(12):
        a = account("personal", "structuring")
        first = moment(2, 45)
        total = 0.0
        for i in range(rng.randint(3, 5)):
            amount = rng.uniform(8600, 9950)
            total += amount
            txn(a, first + timedelta(hours=i * rng.randint(9, 20)), "deposit", amount, "branch-cash")
        txn(a, first + timedelta(days=4), "transfer_out", total * 0.94, f"X-offshore-{n % 3}")

    for n in range(9):
        a = account("personal", "mule")
        first = moment(2, 50)
        total = 0.0
        for i in range(rng.randint(5, 8)):
            amount = rng.uniform(350, 1900)
            total += amount
            txn(a, first + timedelta(hours=i * 2), "transfer_in", amount, f"P-{rng.randint(100, 999)}")
        txn(a, first + timedelta(hours=20), "transfer_out", total * 0.9, f"X-wallet-{n % 2}", "dev-ring-1", 1)

    for n in range(8):
        a = account("personal", "takeover")
        first = moment(10, 50)
        for i in range(5):
            txn(a, moment(0, 9), "card", rng.uniform(5, 90), f"M-{rng.randint(1, 90)}")
        for i in range(2):
            txn(a, first + timedelta(minutes=25 * i), "transfer_out", rng.uniform(2800, 7200), f"X-new-payee-{n}",
                f"dev-takeover-{n % 3}", 1)

    for n in range(7):
        a = account("personal", "card testing")
        first = moment(2, 50)
        for i in range(rng.randint(9, 16)):
            txn(a, first + timedelta(minutes=2 * i), "card", rng.uniform(0.5, 2.0), f"M-probe-{n % 2}",
                "dev-bot-9", 1)
        txn(a, first + timedelta(hours=2), "card", rng.uniform(900, 2400), "M-electronics", "dev-bot-9", 1)

    db.executemany("INSERT INTO accounts VALUES (?,?,?)", accounts)
    db.executemany("INSERT INTO txns VALUES (?,?,?,?,?,?,?,?)", rows)
    db.commit()
