"""Human-reviewed determinations. Every analyst call is stored; an override becomes a new evaluation case."""

from __future__ import annotations

from threading import Lock



LOG: list[dict] = []
LOCK = Lock()
MAX = 200


def record(alert_id: str, agent_verdict: str, analyst_verdict: str, analyst: str, note: str) -> dict:
    entry = {
        "alert_id": alert_id, "agent": agent_verdict, "analyst": analyst_verdict, "analyst_name": analyst, "note": note[:200],
        "overridden": agent_verdict != analyst_verdict,
    }
    with LOCK:
        LOG.append(entry)
        del LOG[:-MAX]
        return {"entry": entry, "overrides": sum(1 for e in LOG if e["overridden"]), "reviews": len(LOG)}


def summary() -> dict:
    with LOCK:
        return {"reviews": len(LOG), "overrides": sum(1 for e in LOG if e["overridden"]), "recent": LOG[-8:][::-1]}
