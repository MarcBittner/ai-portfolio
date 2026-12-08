"""Delivery and recovery measures over past releases, and the one investment they point at."""

from __future__ import annotations

from statistics import median

from .data import FIXES, HISTORY


def report() -> dict:
    failed = [h for h in HISTORY if h[3]]
    causes: dict[str, dict] = {}
    for _, cause, owner, _, minutes, tickets in failed:
        c = causes.setdefault(cause, {"cause": cause, "owner": owner, "count": 0, "minutes": 0, "tickets": 0, "fix": FIXES[cause]})
        c["count"] += 1
        c["minutes"] += minutes
        c["tickets"] += tickets
    ranked = sorted(causes.values(), key=lambda c: (-c["minutes"], -c["tickets"], c["cause"]))
    return {"releases": len(HISTORY), "failed": len(failed), "change_failure_rate": round(100 * len(failed) / len(HISTORY)),
            "median_recovery_min": median(h[4] for h in failed), "support_tickets": sum(h[5] for h in HISTORY),
            "causes": ranked, "invest": ranked[0]}
