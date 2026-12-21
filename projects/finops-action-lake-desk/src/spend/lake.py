"""Day partitions of the billing lake and the reliability targets they are held to."""

from __future__ import annotations

from collections import defaultdict
from datetime import date

from . import data
from .engine import Store

FRESHNESS_DAYS = 1
COMPLETENESS_TARGET = 1.0


def partitions(store: Store) -> list[dict]:
    by_day: dict[date, dict] = defaultdict(lambda: {"rows": 0, "teams": set(), "cost": 0.0})
    for r in store.rows:
        p = by_day[date.fromisoformat(str(r["ChargePeriodStart"]))]
        p["rows"] += 1
        p["teams"].add(r["SubAccountName"])
        p["cost"] += float(r["BilledCost"])
    return [{"day": d.isoformat(), "rows": p["rows"], "teams": len(p["teams"]), "cost": round(p["cost"], 2)}
            for d, p in sorted(by_day.items())]


def slo_report(store: Store) -> dict:
    parts = partitions(store)
    want = len(store.budgets)
    latest = date.fromisoformat(parts[-1]["day"]) if parts else None
    lag = (data.END - latest).days if latest else None
    complete = sum(1 for p in parts if p["teams"] >= want)
    ratio = complete / len(parts) if parts else 0.0
    gaps = [p["day"] for p in parts if p["teams"] < want]
    return {
        "partitions": len(parts), "rows": len(store.rows), "latest": latest.isoformat() if latest else None,
        "slos": [
            {"name": "freshness", "target": f"latest partition at most {FRESHNESS_DAYS} day behind", "value": f"{lag} day(s) behind" if lag is not None else "empty", "met": lag is not None and lag <= FRESHNESS_DAYS},
            {"name": "completeness", "target": "every team present in every partition", "value": f"{ratio:.1%} of partitions", "met": ratio >= COMPLETENESS_TARGET, "gaps": gaps[:5]},
        ],
    }
