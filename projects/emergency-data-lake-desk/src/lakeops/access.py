"""Column grants per role (the shape of Lake Formation column permissions) and the scan cost of a query."""
from __future__ import annotations

from .feeds import FEEDS, PII
from .pipeline import Lake

ROLES = {
    "data_engineer": {"title": "Data engineer", "feeds": set(FEEDS), "pii": False},
    "emergency_manager": {"title": "County emergency manager", "feeds": set(FEEDS), "pii": True},
    "hospital_liaison": {"title": "Hospital liaison", "feeds": {"hospital_beds", "resource_requests"}, "pii": True},
    "federal_analyst": {"title": "Federal analyst", "feeds": {"hospital_beds", "shelter_census", "incident_log"}, "pii": False},
}
USD_PER_TB = 5.0
MIN_BYTES = 10 * 1024 * 1024


class Denied(Exception):
    pass


def query(lake: Lake, role: str, feed: str, columns: list[str], latest_only: bool) -> dict:
    r, state = ROLES[role], lake.feeds[feed]
    if feed not in r["feeds"]:
        raise Denied(f"{r['title']} has no grant on {feed}.")
    columns = [c for c in state["schema"] if c in columns] or list(state["schema"])
    denied = [c for c in columns if c in PII and not r["pii"]]
    allowed = [c for c in columns if c not in denied]
    days = state["days"][-1:] if latest_only else state["days"]
    share = len(columns) / len(state["schema"])
    scanned = max(MIN_BYTES, int(FEEDS[feed]["gb_per_day"] * 1024**3 * len(days) * share))
    where = f"\nWHERE batch = '{days[-1]['day']}'" if latest_only and days else ""
    sql = f"SELECT {', '.join(allowed) or 'NULL'}\nFROM lake_curated.{feed}{where}"
    rows = [{c: row.get(c) for c in allowed} for d in days for row in d["rows"]]
    return {"sql": sql, "columns": allowed, "withheld": denied, "rows": rows[:12], "row_count": len(rows),
            "partitions": len(days), "scanned_gb": round(scanned / 1024**3, 2),
            "cost_usd": round(scanned / 1024**4 * USD_PER_TB, 4)}
