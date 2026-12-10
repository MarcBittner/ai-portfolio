"""Deterministic deviation rules. Every alert carries the source rows that triggered it."""

from __future__ import annotations

# signal -> (low limit, high limit, consecutive samples needed)
LIMITS = {"temp": (36.5, 37.5, 3), "ph": (6.85, 7.25, 3), "do": (30.0, None, 3), "glucose": (1.5, None, 1)}
UNITS = {"temp": "degC", "ph": "pH", "do": "% DO", "glucose": "g/L", "agitation": "rpm"}
NAMES = {"temp": "Temperature", "ph": "pH", "do": "Dissolved oxygen", "glucose": "Glucose"}
FLAT_SAMPLES = 8
LOW_AGITATION = 150
EVIDENCE_ROWS = 4

CAUSES = {
    "agitation_drop": "the stirrer slowed, so less oxygen reached the culture",
    "jacket_control_fault": "the temperature control loop on the vessel jacket stopped holding setpoint",
    "feed_not_delivered": "the glucose feed did not reach the vessel",
    "probe_fault": "the probe is stuck, so the readings are not a measurement of the culture",
    "unknown": "the rows do not show a cause",
}


def _streaks(series: list[dict], bad, need: int):
    streak: list[dict] = []
    for p in [*series, None]:
        if p is not None and bad(p, streak):
            streak.append(p)
            continue
        if len(streak) >= need:
            yield streak
        streak = [p] if p is not None and bad(p, []) else []


def _alert(run: str, signal: str, kind: str, streak: list[dict], need: int, cause: str) -> dict:
    values = [p[signal] for p in streak]
    worst = max(values) if kind == "high" else min(values)
    rows = streak[: EVIDENCE_ROWS - 1]
    extreme = next(p for p in streak if p[signal] == worst)
    if extreme not in rows:
        rows = [*rows, extreme]
    keys = ["row", "hour", signal] + (["agitation"] if signal == "do" else [])
    low, high, _ = LIMITS[signal]
    return {
        "id": f"{run}-{signal}-{kind}-{int(streak[0]['hour'])}",
        "run": run, "signal": signal, "kind": kind,
        "title": f"{NAMES[signal]} {'stuck' if kind == 'flat' else kind}",
        "start_hour": streak[0]["hour"], "caught_hour": streak[need - 1]["hour"], "end_hour": streak[-1]["hour"],
        "value": worst, "unit": UNITS[signal],
        "limit": None if kind == "flat" else (high if kind == "high" else low),
        "samples": len(streak), "cause": cause,
        "evidence": [{k: p[k] for k in keys} for p in rows],
    }


def detect(run: str, points: list[dict]) -> list[dict]:
    alerts = []
    for signal, (low, high, need) in LIMITS.items():
        series = [p for p in points if signal in p]
        if signal != "glucose":
            for s in _streaks(series, lambda p, st, k=signal: not st or p[k] == st[-1][k], FLAT_SAMPLES):
                alerts.append(_alert(run, signal, "flat", s, FLAT_SAMPLES, "probe_fault"))
        if low is not None:
            for s in _streaks(series, lambda p, _, k=signal, v=low: p[k] < v, need):
                if signal == "do":
                    cause = "agitation_drop" if min(p["agitation"] for p in s) < LOW_AGITATION else "unknown"
                else:
                    cause = "feed_not_delivered" if signal == "glucose" else "unknown"
                alerts.append(_alert(run, signal, "low", s, need, cause))
        if high is not None:
            for s in _streaks(series, lambda p, _, k=signal, v=high: p[k] > v, need):
                cause = "jacket_control_fault" if signal == "temp" else "unknown"
                alerts.append(_alert(run, signal, "high", s, need, cause))
    return sorted(alerts, key=lambda a: a["caught_hour"])
