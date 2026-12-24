"""Parallel run: the old spreadsheet's answers against the new object model's, and what explains each gap."""
from datetime import date

from .data import AS_OF
from .pipeline import parse_date, rows

RULES = {
    "sensitive_30_day": "Sensitive items are due every 30 days",
    "skip_turned_in": "Turned-in items leave the hand receipt",
    "deadline_only": "Only deadline faults count as out of service",
}
REPORTS = {
    "overdue": "Overdue inventories",
    "receipt": "Items on hand receipts",
    "deadline": "Items out of service",
}


def overdue(category: str, last: str, sensitive_30: bool = True) -> bool:
    limit = 30 if sensitive_30 and category == "SENSITIVE" else 365
    return (AS_OF - date.fromisoformat(last)).days > limit


def legacy(db) -> dict[str, set]:
    """What the spreadsheet answers, computed on its own raw rows."""
    book = rows(db, "SELECT * FROM raw_property_book")
    return {
        "overdue": {r["serial"] for r in book if r["condition"] != "TURNED IN" and parse_date(r["last_inventory"])
                    and overdue(r["category"], parse_date(r["last_inventory"]))},
        "receipt": {r["serial"] for r in book if r["condition"] != "TURNED IN"},
        "deadline": {r["serial"] for r in rows(db, "SELECT * FROM raw_maintenance")
                     if r["priority"] == "DEADLINE" and not r["closed"]},
    }


def modern(db, on: set[str]) -> dict[str, set]:
    items = rows(db, "SELECT * FROM item")
    if "skip_turned_in" in on:
        items = [i for i in items if i["condition"] != "TURNED IN"]
    orders = rows(db, "SELECT * FROM work_order WHERE closed IS NULL")
    return {
        "overdue": {i["serial"] for i in items
                    if overdue(i["category"], i["last_inventory"], "sensitive_30_day" in on)},
        "receipt": {i["serial"] for i in items},
        "deadline": {o["serial"] for o in orders if "deadline_only" not in on or o["priority"] == "DEADLINE"},
    }


def compare(db, on: set[str], accepted: set[str]) -> dict:
    old, new = legacy(db), modern(db, on)
    held = {r["serial"]: r["reason"] for r in
            rows(db, "SELECT serial, reason FROM property_checked WHERE reason IS NOT NULL")}
    without = {k: modern(db, on | {k}) for k in RULES if k not in on}
    reports, open_rules, open_data = [], set(), set()
    for key, title in REPORTS.items():
        gaps = []
        for serial in sorted(old[key] ^ new[key]):
            side = "old only" if serial in old[key] else "new only"
            rule = next((k for k, alt in without.items() if (serial in alt[key]) == (serial in old[key])), None)
            if rule:
                gaps.append({"serial": serial, "side": side, "kind": "rule", "why": RULES[rule], "rule": rule})
                open_rules.add(rule)
            elif serial in held:
                gaps.append({"serial": serial, "side": side, "kind": "data", "why": held[serial],
                             "accepted": serial in accepted})
                if serial not in accepted:
                    open_data.add(serial)
            else:
                gaps.append({"serial": serial, "side": side, "kind": "unexplained", "why": "no known cause"})
        reports.append({"key": key, "title": title, "old": len(old[key]), "new": len(new[key]), "gaps": gaps})
    unexplained = sum(g["kind"] == "unexplained" for r in reports for g in r["gaps"])
    return {"reports": reports, "go": not (open_rules or open_data or unexplained),
            "open_rules": sorted(open_rules), "open_data": sorted(open_data), "unexplained": unexplained}
