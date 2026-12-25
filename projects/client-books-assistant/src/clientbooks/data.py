"""Invented books for six commercial clients, built the same way on every start."""
from __future__ import annotations

import random
import sqlite3
import threading
from datetime import date, timedelta

AS_OF = date(2026, 11, 30)
MONTHS = [date(2025 + (5 + i) // 12, (5 + i) % 12 + 1, 1) for i in range(18)]

CLIENTS = [
    # id, name, sector, monthly sales in cents, synced, customers
    ("harbor", "Harbor Freight Logistics", "Freight", 61_000_000, AS_OF,
     ["Northwind Grocers", "Ridgeline Steel", "Palmetto Foods", "Kestrel Retail", "Orchard Supply"]),
    ("juniper", "Juniper Dental Group", "Healthcare", 38_000_000, AS_OF,
     ["Plan Alpha", "Plan Beta", "Plan Gamma", "Private patients", "County program"]),
    ("copperline", "Copperline Builders", "Construction", 92_000_000, AS_OF,
     ["Meridian Schools", "Lakeside Partners", "Tern Hospitality", "City Works", "Vale Homes"]),
    ("brightwater", "Brightwater Brewing", "Food and drink", 27_000_000, AS_OF,
     ["Tap Room sales", "Coastal Distributors", "Union Markets", "Alder Restaurants", "Event orders"]),
    ("summit", "Summit Components", "Manufacturing", 74_000_000, AS_OF,
     ["Aster Motors", "Belmont Pumps", "Cardinal Marine", "Delta Tools", "Everly Rail"]),
    ("pinecrest", "Pinecrest Staffing", "Staffing", 45_000_000, date(2026, 9, 14),
     ["Atlas Warehousing", "Beacon Health", "Crown Events", "Dune Retail", "Ember Labs"]),
]

SCHEMA = """
CREATE TABLE client(id TEXT PRIMARY KEY, name TEXT, sector TEXT, synced TEXT);
CREATE TABLE invoice(id TEXT PRIMARY KEY, client TEXT, customer TEXT, issued TEXT, due TEXT, paid TEXT, cents INTEGER);
CREATE TABLE payment(id TEXT PRIMARY KEY, client TEXT, day TEXT, category TEXT, payee TEXT, cents INTEGER);
CREATE TABLE opening(client TEXT PRIMARY KEY, day TEXT, cents INTEGER);
CREATE INDEX i1 ON invoice(client, issued);
CREATE INDEX i2 ON payment(client, day);
"""


def build() -> sqlite3.Connection:
    db = sqlite3.connect(":memory:", check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    for cid, name, sector, sales, synced, customers in CLIENTS:
        rng = random.Random(cid)
        db.execute("INSERT INTO client VALUES(?,?,?,?)", (cid, name, sector, synced.isoformat()))
        db.execute("INSERT INTO opening VALUES(?,?,?)", (cid, MONTHS[0].isoformat(), int(sales * 1.4)))
        n = p = 0
        for mi, month in enumerate(MONTHS):
            if month > synced:
                break
            last_two = mi >= len(MONTHS) - 2
            weights = [30, 24, 20, 15, 11]
            if cid == "summit" and mi >= 13:
                weights = [52, 16, 14, 11, 7]
            for k, customer in enumerate(customers):
                for half in (4, 17):
                    issued = month + timedelta(days=half + rng.randrange(6))
                    if issued > synced:
                        continue
                    cents = int(sales * weights[k] / 100 / 2 * rng.uniform(0.92, 1.08))
                    due = issued + timedelta(days=30)
                    delay = 30 + rng.randrange(-6, 9)
                    if cid == "harbor" and customer == "Ridgeline Steel" and mi >= 13:
                        delay = 200
                    paid = issued + timedelta(days=delay)
                    n += 1
                    db.execute("INSERT INTO invoice VALUES(?,?,?,?,?,?,?)",
                               (f"INV-{cid[:3].upper()}-{n:04d}", cid, customer, issued.isoformat(), due.isoformat(),
                                paid.isoformat() if paid <= synced else None, cents))
            spend = [("payroll", "Payroll run", 0.42), ("suppliers", "Main supplier", 0.31), ("rent", "Landlord", 0.07),
                     ("debt", "Term loan", 0.05), ("other", "Operating costs", 0.11)]
            for day, (category, payee, share) in zip((27, 12, 2, 15, 20), spend, strict=True):
                when = month + timedelta(days=day - 1)
                if when > synced:
                    continue
                cents = int(sales * share * rng.uniform(0.96, 1.04))
                if category == "rent" or category == "debt":
                    cents = int(sales * share)
                if cid == "copperline" and category == "suppliers" and last_two:
                    cents = int(cents * 1.75)
                if cid == "brightwater" and category == "payroll" and mi == len(MONTHS) - 1:
                    cents = int(cents * 1.38)
                p += 1
                db.execute("INSERT INTO payment VALUES(?,?,?,?,?,?)",
                           (f"PAY-{cid[:3].upper()}-{p:04d}", cid, when.isoformat(), category, payee, cents))
    db.commit()
    return db


DB = build()
LOCK = threading.Lock()


def q(sql: str, *args) -> list[dict]:
    with LOCK:
        return [dict(r) for r in DB.execute(sql, args)]


def clients() -> list[dict]:
    return q("SELECT * FROM client ORDER BY name")
