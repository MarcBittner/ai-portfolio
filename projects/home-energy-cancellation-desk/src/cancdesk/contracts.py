"""Data contracts: each rule names its column, its owner and what downstream reads that column."""
from __future__ import annotations

from datetime import date

RULES = [
    ("id_unique", "id", "one row per project", "Operations", ["cancellation rate", "cycle time", "call list"]),
    ("status_known", "status", "status is open, installed or cancelled", "Operations",
     ["cancellation rate", "cycle time", "model training"]),
    ("dates_in_order", "closed_on", "close date is not before signing date", "Operations",
     ["cycle time", "model training"]),
    ("financing_present", "financing", "financing is loan, lease or cash", "Finance", ["model monitoring"]),
    ("value_positive", "value", "contract value is above zero", "Finance", ["money at risk on the call list"]),
]


def _broken(name: str, row: dict, seen: set[str]) -> bool:
    if name == "id_unique":
        return row["id"] in seen
    if name == "status_known":
        return row["status"] not in ("open", "installed", "cancelled")
    if name == "dates_in_order":
        return bool(row["closed_on"]) and date.fromisoformat(row["closed_on"]) < date.fromisoformat(row["signed_on"])
    if name == "financing_present":
        return row["financing"] not in ("loan", "lease", "cash")
    return row["value"] <= 0


def check(feed: list[dict], existing: set[str]) -> tuple[list[dict], list[dict], list[dict]]:
    """Returns (accepted rows, quarantined rows with reasons, per-rule results)."""
    seen = set(existing)
    accepted, held = [], []
    failures: dict[str, list[str]] = {r[0]: [] for r in RULES}
    for row in feed:
        bad = [r for r in RULES if _broken(r[0], row, seen)]
        seen.add(row["id"])
        if bad:
            held.append({"id": row["id"], "why": "; ".join(r[2] for r in bad),
                         "got": ", ".join(f"{r[1]}={row[r[1]]}" for r in bad), "owner": bad[0][3]})
            for r in bad:
                failures[r[0]].append(row["id"])
        else:
            accepted.append(row)
    results = [{"rule": text, "column": col, "owner": owner, "used_by": used, "failed": len(failures[name])}
               for name, col, text, owner, used in RULES]
    return accepted, held, results
