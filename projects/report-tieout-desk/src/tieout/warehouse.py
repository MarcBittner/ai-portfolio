"""Invented source extracts (Salesforce, NetSuite, SQL Server) loaded into an in-memory star schema."""

from __future__ import annotations

import random
import sqlite3

MONTH = "2026-11"
REGIONS = ["East", "Central", "West"]
PRODUCTS = ["Practice management", "Card processing", "Patient statements"]

SCHEMA = """
create table dim_account(account_key integer primary key, account_name text, region text, is_test integer);
create table dim_product(product_key integer primary key, product_name text);
create table fact_opportunity(opp_id text primary key, account_key integer, product_key integer,
  stage text, amount_cents integer, close_utc text, netsuite_order text);
create table fact_order(order_no text primary key, account_key integer, product_key integer,
  amount_cents integer, order_date text);
create table fact_payment(payment_id integer primary key, order_no text, amount_cents integer, paid_date text);
"""


def build() -> sqlite3.Connection:
    rng = random.Random(41)
    db = sqlite3.connect(":memory:", check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    names = ["Alder", "Birch", "Cedar", "Dogwood", "Elm", "Fir", "Ginkgo", "Hazel", "Iris", "Juniper",
             "Larch", "Maple", "Nutmeg", "Oak", "Poplar", "Quince", "Rowan", "Spruce", "Teak", "Willow"]
    kinds = ["Dental Group", "Family Medicine", "Eye Care", "Physical Therapy", "Pediatrics"]
    for i, n in enumerate(names, 1):
        db.execute("insert into dim_account values(?,?,?,0)", (i, f"{n} {kinds[i % 5]}", REGIONS[i % 3]))
    db.execute("insert into dim_account values(99,'ZZ Training Practice','East',1)")
    db.executemany("insert into dim_product values(?,?)", list(enumerate(PRODUCTS, 1)))

    def opp(n, acct, prod, cents, close, order, stage="Closed Won"):
        db.execute("insert into fact_opportunity values(?,?,?,?,?,?,?)",
                   (f"OPP-{n:04d}", acct, prod, stage, cents, close, order))

    def order(no, acct, prod, cents, date):
        db.execute("insert into fact_order values(?,?,?,?,?)", (no, acct, prod, cents, date))

    n = 0
    for i in range(46):
        n += 1
        acct, prod = 1 + i % 20, 1 + i % 3
        cents = rng.randrange(12, 180) * 10000
        day = 2 + i % 25
        no = f"SO-{5100 + n}"
        opp(n, acct, prod, cents, f"{MONTH}-{day:02d}T18:00:00", no)
        order(no, acct, prod, cents, f"{MONTH}-{day:02d}")
        if i % 4:
            db.execute("insert into fact_payment(order_no,amount_cents,paid_date) values(?,?,?)",
                       (no, cents, f"{MONTH}-{min(day + 3, 30):02d}"))
    # A rep re-entered a deal: same account, product, amount and order number.
    for src in ("OPP-0007", "OPP-0019"):
        r = db.execute("select * from fact_opportunity where opp_id=?", (src,)).fetchone()
        n += 1
        opp(n, r["account_key"], r["product_key"], r["amount_cents"], r["close_utc"], r["netsuite_order"])
    # Closed at 5:30 pm Pacific on the last day of November, which is December in UTC.
    n += 1
    opp(n, 4, 2, 640000, "2026-12-01T01:30:00", f"SO-{5100 + n}")
    order(f"SO-{5100 + n}", 4, 2, 640000, "2026-11-30")
    # Closed 7 pm Pacific on 31 October, which is November in UTC.
    n += 1
    opp(n, 9, 1, 420000, "2026-11-01T02:00:00", f"SO-{5100 + n}")
    order(f"SO-{5100 + n}", 9, 1, 420000, "2026-10-31")
    n += 1
    opp(n, 99, 1, 2500000, f"{MONTH}-12T17:00:00", None)
    for acct, prod, cents in ((11, 3, 380000), (14, 1, 910000)):
        n += 1
        opp(n, acct, prod, cents, f"{MONTH}-27T19:00:00", None)
    # Discount applied on the order but never written back to the opportunity.
    for target, less in (("OPP-0012", 90000), ("OPP-0033", 45000)):
        r = db.execute("select netsuite_order from fact_opportunity where opp_id=?", (target,)).fetchone()
        db.execute("update fact_order set amount_cents = amount_cents - ? where order_no=?", (less, r[0]))
        db.execute("update fact_payment set amount_cents = amount_cents - ? where order_no=?", (less, r[0]))
    n += 1
    opp(n, 6, 2, 700000, f"{MONTH}-20T18:00:00", None, stage="Negotiation")
    db.commit()
    return db
