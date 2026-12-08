"""Seeded synthetic money-movement data for three fictional customers (tenants)."""

from __future__ import annotations

import random
import sqlite3
from datetime import date, timedelta

TODAY = date(2026, 6, 30)
START = date(2026, 1, 1)

TENANTS = {
    "t_halcyon": {"name": "Halcyon Pay", "scale": 1.0, "bias": {"ach": 5, "wire": 1, "card": 3, "rtp": 1}},
    "t_northfield": {"name": "Northfield Remit", "scale": 0.7, "bias": {"ach": 1, "wire": 5, "card": 1, "rtp": 2}},
    "t_brightwire": {"name": "Brightwire", "scale": 1.3, "bias": {"ach": 2, "wire": 1, "card": 2, "rtp": 6}},
}
RAILS = ["ach", "wire", "card", "rtp"]
REGIONS = ["west", "east", "central", "south"]
STATUSES = ["settled", "failed", "pending", "reversed"]
_FIRST = ["Alder", "Birch", "Cedar", "Dune", "Elm", "Fjord", "Glen", "Harbor", "Iris", "Juniper"]
_LAST = ["Logistics", "Foods", "Clinic", "Studio", "Freight", "Labs", "Supply", "Works"]

SCHEMA = (
    "CREATE TABLE transfers (id INTEGER PRIMARY KEY, tenant_id TEXT NOT NULL, created_at TEXT NOT NULL,"
    " customer TEXT NOT NULL, rail TEXT NOT NULL, region TEXT NOT NULL, status TEXT NOT NULL,"
    " amount REAL NOT NULL, fee REAL NOT NULL)"
)


def customers(tenant: str, n: int = 10) -> list[str]:
    rng = random.Random(f"cust-{tenant}")
    names = [f"{a} {b}" for a in _FIRST for b in _LAST]
    rng.shuffle(names)
    return names[:n]


def build() -> sqlite3.Connection:
    db = sqlite3.connect(":memory:", check_same_thread=False)
    db.execute(SCHEMA)
    rows = []
    n = 0
    days = (TODAY - START).days + 1
    for tid, t in TENANTS.items():
        rng = random.Random(f"data-{tid}")
        cust = customers(tid)
        weights = [1.0 / (i + 1) ** 0.8 for i in range(len(cust))]
        rails = list(t["bias"])
        rail_w = [t["bias"][r] for r in rails]
        for d in range(days):
            day = START + timedelta(days=d)
            growth = 1 + 0.5 * d / days
            for _ in range(int(round((14 if day.weekday() < 5 else 6) * t["scale"] * growth))):
                rail = rng.choices(rails, rail_w)[0]
                region = rng.choices(REGIONS, [3, 3, 2, 2])[0]
                fail_p = {"ach": 0.05, "wire": 0.02, "card": 0.04, "rtp": 0.02}[rail]
                if tid == "t_halcyon" and rail == "ach" and day >= date(2026, 5, 1):
                    fail_p = 0.22
                r = rng.random()
                status = ("failed" if r < fail_p else "reversed" if r < fail_p + 0.015
                          else "pending" if day >= TODAY - timedelta(days=1) and r < 0.6 else "settled")
                base = {"ach": 800, "wire": 6500, "card": 120, "rtp": 1500}[rail]
                amount = round(rng.lognormvariate(0, 0.8) * base / 1.4, 2)
                fee = round(amount * {"ach": 0.002, "wire": 0.004, "card": 0.029, "rtp": 0.006}[rail] + 0.25, 2)
                n += 1
                rows.append((n, tid, day.isoformat(), rng.choices(cust, weights)[0], rail, region,
                             status, amount, fee))
    db.executemany("INSERT INTO transfers VALUES (?,?,?,?,?,?,?,?,?)", rows)
    db.execute("CREATE INDEX ix_tenant ON transfers(tenant_id, created_at)")
    db.commit()
    db.set_authorizer(_authorizer)
    return db


def _authorizer(action, arg1, arg2, dbname, source):
    import sqlite3 as s

    if action == s.SQLITE_SELECT or action == s.SQLITE_FUNCTION:
        return s.SQLITE_OK
    if action == s.SQLITE_READ and arg1 == "transfers":
        return s.SQLITE_OK
    return s.SQLITE_DENY
