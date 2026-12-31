"""Made-up sales data, a legacy report estate, and the rules that rationalise and validate it."""

import datetime as dt
import random
import re
import sqlite3

REGIONS = ["East", "Central", "West", "South"]
CHANNELS = ["Online", "Field sales", "Partner"]
MONTHS = ["2026-07", "2026-08", "2026-09"]


def _orders() -> list[tuple]:
    r = random.Random(7)
    rows = []
    for i in range(1, 901):
        ordered = dt.date(2026, 7, 1) + dt.timedelta(days=r.randrange(92))
        cancelled = r.random() < 0.06
        shipped = ordered + dt.timedelta(days=r.choice([0, 1, 1, 2, 3, 5, 9]))
        gross = r.randrange(4000, 250000) / 100
        discount = round(gross * r.choice([0, 0, 0.05, 0.1]), 2)
        returned = round((gross - discount) * r.choice([0.25, 0.5, 1]), 2) if r.random() < 0.08 else 0
        rows.append((i, ordered.isoformat(), shipped.isoformat(), r.choice(REGIONS), r.choice(CHANNELS),
                     "cancelled" if cancelled else "complete", gross, discount, returned,
                     r.randrange(400, 4000) / 100))
    return rows


ORDERS = _orders()


def database() -> sqlite3.Connection:
    db = sqlite3.connect(":memory:", check_same_thread=False)
    db.execute("CREATE TABLE orders(order_id INTEGER PRIMARY KEY, order_date TEXT, ship_date TEXT, region TEXT,"
               " channel TEXT, status TEXT, gross REAL, discount REAL, returned REAL, freight REAL)")
    db.executemany("INSERT INTO orders VALUES (?,?,?,?,?,?,?,?,?,?)", ORDERS)
    db.execute("PRAGMA query_only = ON")
    return db


METRICS = {
    "revenue": {"label": "Net revenue", "money": True, "options": ["date", "cancelled", "returns"]},
    "orders": {"label": "Order count", "money": False, "options": ["date", "cancelled"]},
    "freight": {"label": "Freight cost", "money": True, "options": ["date", "cancelled"]},
}
OPTIONS = {
    "date": {"label": "Month is taken from", "values": {"order": "Order date", "ship": "Ship date"}},
    "cancelled": {"label": "Cancelled orders", "values": {"exclude": "Left out", "include": "Counted"}},
    "returns": {"label": "Returned amounts", "values": {"subtract": "Subtracted", "ignore": "Not subtracted"}},
}
DEFAULTS = {"date": "order", "cancelled": "exclude", "returns": "subtract"}
DIMENSIONS = {"region": "region", "channel": "channel"}


def sql(metric: str, by: str, definition: dict) -> str:
    """Every SQL fragment comes from a fixed table here; callers pass keys that are checked first."""
    date = {"order": "order_date", "ship": "ship_date"}[definition["date"]]
    value = {
        "revenue": "SUM(gross - discount - returned)" if definition["returns"] == "subtract" else "SUM(gross - discount)",
        "orders": "COUNT(*)",
        "freight": "SUM(freight)",
    }[metric]
    where = [f"substr({date}, 1, 7) IN ('{MONTHS[0]}', '{MONTHS[1]}', '{MONTHS[2]}')"]
    if definition["cancelled"] == "exclude":
        where.append("status <> 'cancelled'")
    return (f"SELECT substr({date}, 1, 7) AS month, {DIMENSIONS[by]} AS {by}, ROUND({value}, 2) AS value\n"
            f"FROM orders\nWHERE {' AND '.join(where)}\nGROUP BY 1, 2\nORDER BY 1, 2")


# The reports whose old query is known, so the rebuilt one can be checked against it.
CHECKED = {
    "R01": {"metric": "revenue", "by": "region", "legacy": {"date": "ship", "cancelled": "exclude", "returns": "subtract"}},
    "R02": {"metric": "revenue", "by": "channel", "legacy": {"date": "order", "cancelled": "exclude", "returns": "ignore"}},
    "R03": {"metric": "orders", "by": "region", "legacy": {"date": "order", "cancelled": "include", "returns": "subtract"}},
    "R04": {"metric": "freight", "by": "region", "legacy": {"date": "order", "cancelled": "exclude", "returns": "subtract"}},
}

# id, name, owner, views in 90 days, days since last run, custom calculations, fields
REPORTS = [
    ("R01", "Monthly net revenue by region", "Finance", 412, 1, 6, "month region net_revenue returns"),
    ("R02", "Channel sales summary", "Sales", 288, 1, 3, "month channel net_revenue discount"),
    ("R03", "Order volume by region", "Operations", 190, 2, 1, "month region order_count"),
    ("R04", "Freight cost by region", "Logistics", 97, 3, 2, "month region freight"),
    ("R05", "Regional revenue (old copy)", "Finance", 14, 40, 6, "month region net_revenue returns"),
    ("R06", "Channel sales for Monday call", "Sales", 31, 6, 3, "month channel net_revenue discount"),
    ("R07", "Order volume export", "Operations", 8, 25, 0, "month region order_count"),
    ("R08", "2023 reorganisation tracker", "Finance", 0, 610, 4, "region headcount cost_center"),
    ("R09", "Fax order log", "Operations", 0, 900, 0, "order_id fax_number"),
    ("R10", "Promo code test, spring", "Marketing", 2, 270, 2, "month promo_code net_revenue"),
    ("R11", "Discount approvals", "Sales", 64, 5, 5, "month channel discount approver"),
    ("R12", "Late shipment list", "Logistics", 143, 1, 4, "region order_id ship_delay"),
    ("R13", "Late shipments (Ana's version)", "Logistics", 9, 33, 4, "region order_id ship_delay"),
    ("R14", "Returns by reason", "Service", 75, 4, 7, "month return_reason returns"),
    ("R15", "Warehouse pick sheet", "Operations", 0, 420, 1, "order_id bin"),
    ("R16", "Board pack page 3", "Finance", 22, 12, 11, "month region channel net_revenue margin"),
]
EFFORT = {"Simple": 2, "Medium": 6, "Complex": 16}
DECISIONS = ["Rebuild", "Merge", "Retire"]


def complexity(calcs: int) -> str:
    return "Simple" if calcs <= 1 else "Medium" if calcs <= 5 else "Complex"


def overlap(a: str, b: str) -> float:
    x, y = set(a.split()), set(b.split())
    return len(x & y) / len(x | y)


def assess(overrides: dict) -> list[dict]:
    out, kept = [], []
    for rid, name, owner, views, idle, calcs, fields in sorted(REPORTS, key=lambda r: -r[3]):
        twin = next((k for k in kept if overlap(k[1], fields) >= 0.8), None)
        if views == 0 or idle > 180:
            decision, why = "Retire", f"{views} views in 90 days, last run {idle} days ago"
        elif twin:
            decision, why = "Merge", f"Same fields as {twin[0]}, which is viewed more"
        else:
            decision, why = "Rebuild", f"{views} views in 90 days"
            kept.append((rid, fields))
        row = {"id": rid, "name": name, "owner": owner, "views": views, "idle_days": idle,
               "complexity": complexity(calcs), "decision": decision, "why": why, "checked": rid in CHECKED,
               "overridden": False}
        if rid in overrides:
            row.update(decision=overrides[rid]["decision"], why="Changed by you: " + overrides[rid]["reason"],
                       overridden=True)
        row["days"] = EFFORT[row["complexity"]] / 2 if row["decision"] == "Rebuild" else 0
        out.append(row)
    return sorted(out, key=lambda r: r["id"])


def _run(db: sqlite3.Connection, metric: str, by: str, definition: dict) -> dict:
    return {(m, g): v for m, g, v in db.execute(sql(metric, by, definition))}


def _diffs(old: dict, new: dict) -> list[dict]:
    return [{"month": k[0], "group": k[1], "old": old.get(k, 0), "new": new.get(k, 0),
             "gap": round(new.get(k, 0) - old.get(k, 0), 2)}
            for k in sorted(old.keys() | new.keys()) if abs(new.get(k, 0) - old.get(k, 0)) > 0.005]


def validate(db: sqlite3.Connection, rid: str, definition: dict) -> dict:
    spec = CHECKED[rid]
    metric, by = spec["metric"], spec["by"]
    old = _run(db, metric, by, spec["legacy"])
    new = _run(db, metric, by, definition)
    diffs = _diffs(old, new)
    hint = None
    if diffs:
        # Try each single change and name the one that closes the most cells.
        tries = []
        for opt in METRICS[metric]["options"]:
            for value in OPTIONS[opt]["values"]:
                if value != definition[opt]:
                    left = len(_diffs(old, _run(db, metric, by, {**definition, opt: value})))
                    tries.append((left, opt, value))
        left, opt, value = min(tries)
        if left < len(diffs):
            text = f"{OPTIONS[opt]['label']}: {OPTIONS[opt]['values'][value]}"
            hint = {"option": opt, "value": value, "cells_left": left, "text": text}
    return {"id": rid, "metric": METRICS[metric], "by": by, "definition": {o: definition[o] for o in METRICS[metric]["options"]},
            "cells": len(old.keys() | new.keys()), "differences": diffs, "hint": hint,
            "old_total": round(sum(old.values()), 2), "new_total": round(sum(new.values()), 2),
            "sql": sql(metric, by, definition)}


MONTH_WORDS = {"july": "2026-07", "august": "2026-08", "september": "2026-09"}


def ask(db: sqlite3.Connection, question: str) -> dict:
    q = question.lower()
    metric = next((m for m, words in (("freight", r"freight|shipping cost"), ("revenue", r"revenue|sales"),
                                      ("orders", r"orders?\b")) if re.search(words, q)), None)
    unknown = re.search(r"profit|margin|salar|customer|forecast|why|predict|headcount", q)
    if not metric or unknown:
        return {"answered": False, "text": "The governed model holds net revenue, order count and freight cost, "
                "by region or channel, for July to September 2026. It does not answer this one."}
    by = "channel" if "channel" in q else "region"
    wanted = next((m for w, m in MONTH_WORDS.items() if w in q), None)
    rows = [(m, g, v) for m, g, v in db.execute(sql(metric, by, DEFAULTS)) if wanted in (None, m)]
    groups: dict = {}
    for _, g, v in rows:
        groups[g] = round(groups.get(g, 0) + v, 2)
    period = next((w.title() for w, m in MONTH_WORDS.items() if m == wanted), "July to September")
    return {"answered": True, "title": f"{METRICS[metric]['label']} by {by}, {period} 2026",
            "money": METRICS[metric]["money"], "rows": sorted(groups.items(), key=lambda x: -x[1]),
            "sql": sql(metric, by, DEFAULTS)}
