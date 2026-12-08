"""Deterministic alert rules. The model never decides whether to alert."""
from __future__ import annotations

from statistics import median

SI_LIMIT = 0.9
PERSIST = 3
TREND_RISE = 15
TREND_RUN = 8
CALIBRATION = 20
REFRACTORY_S = 300

DETECTORS = ("naive-si", "persistent-si", "persistent-si+trend")


def shock_index(r: dict) -> float:
    return r["hr"] / max(r["sbp"], 1)


def _fires(readings: list[dict], name: str) -> list[tuple[int, str]]:
    base = median(r["hr"] for r in readings[:CALIBRATION]) if len(readings) >= CALIBRATION else None
    si_run = trend_run = 0
    out = []
    for i, r in enumerate(readings):
        high = shock_index(r) >= SI_LIMIT
        si_run = si_run + 1 if high else 0
        trend_run = trend_run + 1 if (base is not None and i >= CALIBRATION and r["hr"] >= base + TREND_RISE) else 0
        if name == "naive-si" and high:
            out.append((r["ts"], "shock index >= 0.9"))
        elif name != "naive-si" and si_run == PERSIST:
            out.append((r["ts"], f"shock index >= 0.9 for {PERSIST} readings"))
        elif name == "persistent-si+trend" and trend_run == TREND_RUN:
            out.append((r["ts"], f"heart rate {TREND_RISE}+ above baseline for {TREND_RUN} readings"))
    return out


def alerts(readings: list[dict], name: str = "persistent-si+trend") -> list[dict]:
    last = None
    out = []
    for ts, rule in _fires(readings, name):
        if last is None or ts - last >= REFRACTORY_S:
            out.append({"ts": ts, "rule": rule})
            last = ts
    return out

