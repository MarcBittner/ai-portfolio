"""Metric dictionary, the overlapping reports found in an audit, and row-level security checks."""

from __future__ import annotations

import sqlite3

from . import measures
from .warehouse import REGIONS

METRICS = [
    {"name": "Bookings", "meaning": "Value of deals won in the month, one per NetSuite order, Pacific time.",
     "source": "Salesforce Opportunity", "grain": "one opportunity", "owner": "Sales operations",
     "check": "Ties to NetSuite sales orders, apart from orders not yet entered and known amount changes."},
    {"name": "Ordered revenue", "meaning": "Value of sales orders dated in the month.",
     "source": "NetSuite sales order", "grain": "one order", "owner": "Finance",
     "check": "Control total for Bookings."},
    {"name": "Cash collected", "meaning": "Payments received in the month.",
     "source": "SQL Server payments table", "grain": "one payment", "owner": "Finance",
     "check": "Never above ordered revenue for the same orders."},
]

REPORTS = [
    ("Sales leadership dashboard", "Power BI", ("closed_won",)),
    ("Finance monthly pack", "Excel workbook", ("closed_won", "test", "pacific", "dedupe")),
    ("Marketing funnel report", "Salesforce report", ()),
]

USERS = {"east.manager": "East", "central.manager": "Central", "west.manager": "West", "finance.lead": None}


def duplicate_reports(db: sqlite3.Connection) -> list[dict]:
    return [{"report": name, "tool": tool, "rules": [measures.RULES[r][0] for r in rules],
             "bookings_cents": measures.bookings(db, set(rules))} for name, tool, rules in REPORTS]


def collected_cents(db: sqlite3.Connection) -> int:
    return db.execute("select coalesce(sum(amount_cents),0) from fact_payment").fetchone()[0]


def access_test(db: sqlite3.Connection, user: str, filtered: bool = True) -> dict:
    """What a signed-in user sees, checked against an independent per-region total."""
    region = USERS[user]
    rules = {"closed_won", "test", "pacific", "dedupe"}
    seen = measures.bookings(db, rules, region if filtered else None)
    by_region = {r: measures.bookings(db, rules, r) for r in REGIONS}
    expected = by_region[region] if region else sum(by_region.values())
    visible = db.execute("select count(*) from dim_account where is_test=0 and (:r is null or region=:r)",
                         {"r": region if filtered else None}).fetchone()[0]
    return {"user": user, "role_filter": f'dim_account[region] = "{region}"' if region else "none (sees all regions)",
            "bookings_cents": seen, "expected_cents": expected, "accounts_visible": visible,
            "passed": seen == expected}
