"""Multiwindow, multi-burn-rate alerting (the Google SRE Workbook, chapter 5) replayed over a synthetic incident."""

from __future__ import annotations

from .fleet import Scenario
from .rules import check

TARGET = 0.999
INCIDENT_START = 4 * 24 * 60
INCIDENT_END = INCIDENT_START + 45
HORIZON = INCIDENT_END + 90
RULES = (("page-fast", "slo-success-fast", 14.4, 60, 5), ("page-medium", "slo-success-fast", 6.0, 360, 30), ("ticket-slow", "slo-success-slow", 1.0, 3 * 1440, 360))


def error_ratio(minute: int) -> float:
    """payments: 0.03% background failures, 8% while the incident lasts."""
    return 0.08 if INCIDENT_START <= minute < INCIDENT_END else 0.0003


def replay(sc: Scenario, rules: list[dict]) -> dict:
    blind = {f["consumer"] for f in check(sc, rules)}
    if any(f["rule"] == "tenant-isolation" and "workflow_completed" in f["why"] for f in check(sc, rules)):
        blind |= {"slo-success-fast", "slo-success-slow"}
    prefix = [0.0]
    for m in range(HORIZON):
        prefix.append(prefix[-1] + error_ratio(m))

    def burn(end: int, window: int) -> float:
        start = max(0, end - window)
        return (prefix[end] - prefix[start]) / (end - start) / (1 - TARGET)

    alerts = []
    for name, consumer, threshold, long_w, short_w in RULES:
        fired = None
        if consumer not in blind:
            fired = next((t - INCIDENT_START for t in range(INCIDENT_START, HORIZON) if burn(t, long_w) > threshold and burn(t, short_w) > threshold), None)
        alerts.append({"name": name, "threshold": threshold, "windows": f"{long_w // 60}h / {short_w}m" if long_w < 1440 else f"{long_w // 1440}d / {short_w // 60}h",
                       "blind": consumer in blind, "fired_after_min": fired})
    spent = sum(error_ratio(m) for m in range(INCIDENT_START, INCIDENT_END)) / ((1 - TARGET) * 30 * 1440)
    chart = [{"t": t - INCIDENT_START, "burn": round(burn(t, 5), 1)} for t in range(INCIDENT_START - 30, HORIZON, 3)]
    return {"target": TARGET, "duration_min": INCIDENT_END - INCIDENT_START, "budget_spent_pct": round(spent * 100, 1), "alerts": alerts, "chart": chart}
