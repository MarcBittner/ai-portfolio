"""Maintenance cost per app and the open capacity it leaves. Hours are stated assumptions, not measurements."""
from __future__ import annotations

from typing import Any

from .catalog import APPS, TICKETS

ENGINEER_HOURS = 120.0
REVIEW_SHARE = 0.2


def report(merged: set[str]) -> dict[str, Any]:
    done = {TICKETS[t].app for t in merged if t in TICKETS}
    rows = [{"app": a.name, "does": a.does, "creators": a.creators, "hours_by_hand": a.hours_by_hand,
             "hours_now": round(a.hours_by_hand * REVIEW_SHARE, 1) if a.id in done else a.hours_by_hand,
             "on_agent": a.id in done, "partner_review": a.review} for a in APPS.values()]
    spent = round(sum(r["hours_now"] for r in rows), 1)
    return {"rows": rows, "engineer_hours": ENGINEER_HOURS, "maintenance_hours": spent,
            "open_hours": round(ENGINEER_HOURS - spent, 1),
            "assumption": f"An app handled by the agent costs {int(REVIEW_SHARE * 100)}% of its by-hand hours (review time)."}


def runbook(app_id: str) -> str:
    a = APPS[app_id]
    t = next(t for t in TICKETS.values() if t.app == app_id)
    m = t.manifest
    return "\n".join([
        f"# {a.name}", f"What it does: {a.does}. Used by {a.creators} creators.",
        f"Permissions: {', '.join(m['scopes']) or 'none'}. Partner review: {a.review}.",
        "Fields read: " + ", ".join(f"{k} <- {v}" for k, v in m["map"].items()),
        f"Peak load tested: {t.peak_per_min} events/min.",
        f"Open ticket: {t.id} {t.title}.",
        "Roll back: redeploy the previous manifest.",
    ])
