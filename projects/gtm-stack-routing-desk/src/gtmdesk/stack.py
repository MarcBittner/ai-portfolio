"""Keep, cut, consolidate or fix, with the reason."""
from .data import TOOLS

VERDICTS = ("Keep", "Cut", "Consolidate", "Fix integration")
MANUAL = ("CSV upload by hand", "No connection")


def _use(t: tuple) -> float:
    return t[4] / t[3]


def recommend(t: tuple) -> tuple[str, str]:
    name, job, _cost, seats, active, _owner, path, _days = t
    if path == "System of record":
        return "Keep", "Everything else reports into it"
    rivals = [r for r in TOOLS if r[1] == job and r[0] != name]
    best = max(rivals, key=_use, default=None)
    if best and _use(best) > _use(t):
        return "Consolidate", f"Same job as {best[0]}, which more of its seats use"
    if _use(t) < 0.3:
        return "Cut", f"Only {active} of {seats} seats used it in the last 30 days"
    if path in MANUAL:
        return "Fix integration", f"In use, but its data path into the CRM is: {path}"
    return "Keep", f"{active} of {seats} seats in use and synced to the CRM"


def audit(overrides: dict[str, str] | None = None) -> dict:
    overrides = overrides or {}
    rows = []
    for t in TOOLS:
        name, job, cost, seats, active, owner, path, days = t
        suggested, reason = recommend(t)
        verdict = overrides.get(name) if overrides.get(name) in VERDICTS else suggested
        rows.append({"name": name, "job": job, "cost": cost, "seats": seats, "active": active,
                     "owner": owner, "path": path, "renews_in": days, "suggested": suggested,
                     "verdict": verdict, "reason": reason,
                     "cost_per_user": round(cost / active) if active else cost})
    dropped = [r for r in rows if r["verdict"] in ("Cut", "Consolidate")]
    return {
        "tools": rows,
        "totals": {
            "tools": len(rows),
            "annual_spend": sum(r["cost"] for r in rows),
            "annual_savings": sum(r["cost"] for r in dropped),
            "tools_dropped": len(dropped),
            "no_owner": sum(1 for r in rows if not r["owner"]),
            "decide_within_90_days": sum(1 for r in dropped if r["renews_in"] <= 90),
        },
    }
