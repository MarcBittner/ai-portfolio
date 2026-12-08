"""Monthly results review and runbook, generated from the session's own run and config."""

from __future__ import annotations

import math

from gadesk.backwards import extract
from gadesk.data import BY_ID

MIN_MANUAL, MIN_AUTO, MIN_HUMAN = 22.0, 1.0, 6.0
MONTH = 1900


def results(runs: dict[str, dict], decisions: dict[str, str]) -> dict:
    if not runs:
        return {}
    n = len(runs)
    auto = [r for r in runs.values() if r["decision"]["action"] == "auto"]
    queued = [r for r in runs.values() if r["decision"]["action"] == "human"]
    costly = [r for r in auto if BY_ID[r["ticket"]].action == "human"]
    avg = math.fsum(MIN_AUTO if r["decision"]["action"] == "auto" else MIN_HUMAN
                    for r in runs.values()) / n
    target = next(m for m in extract()["metrics"] if m["name"] == "Handling time per exception")
    return {
        "tickets": n, "auto": len(auto), "queued": len(queued),
        "decided": len(decisions), "pending": len(queued) - len(decisions),
        "avg_minutes": round(avg, 1), "baseline_minutes": MIN_MANUAL,
        "target_minutes": target["target"], "time_met": avg <= target["target"],
        "hours_saved_month": round((MIN_MANUAL - avg) * MONTH / 60),
        "costly_errors": len(costly),
        "assumptions": f"{MIN_AUTO:g} min per automatic case and {MIN_HUMAN:g} min per approved "
                       f"case are assumptions, not measurements; projection uses {MONTH:,} "
                       "emails a month from the notes",
        "not_measurable_here": ["Vendor wait for an answer (needs production timestamps)",
                                "Duplicate payments per quarter (needs a quarter of data)"],
    }


def runbook(cfg: dict) -> list[dict]:
    return [
        {"title": "What it does", "body": f"Classifies vendor emails ({cfg['classify']}), "
         "looks facts up in the ERP, and either answers or queues for a person. Anything over "
         f"${cfg['human_limit']:,} or touching bank details is never automatic."},
        {"title": "Alert: model fallback", "body": "If more than 20% of classifications in a day "
         "report the fallback tier or 'gateway unavailable', page the on-call engineer. Safe "
         "state: unclear emails queue for a person; nothing is auto-approved on a failed call."},
        {"title": "Alert: queue age", "body": "Oldest unapproved item over 1 business day: "
         "notify the controller. The agent never approves its own queue."},
        {"title": "Incident: wrong automatic action", "body": "1. Switch classifier to rules in "
         "configuration (no deploy). 2. Export the audit chain and verify it. 3. List every auto "
         "action since the last good eval. 4. Re-run the eval; do not re-enable until GO."},
        {"title": "Change a model", "body": "Edit the per-step provider, run the eval, read the "
         "gate. BLOCKED means the swap does not ship."},
        {"title": "Monthly review", "body": "Compare the results table with the success metrics "
         "agreed in the working-backwards document; list metrics that could not be measured and "
         "what data would fix that."},
    ]
