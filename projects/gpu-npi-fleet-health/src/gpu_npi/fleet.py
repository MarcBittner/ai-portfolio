"""Production fleet health: level, trend and error-burst detectors against the same baseline."""

from __future__ import annotations

import statistics
from typing import Any

from .baseline import UNITS

TREND_WINDOW = 7
TREND_DROP = 0.02
TREND_R2 = 0.6
LEVEL_DAYS = 3
ECC_FAIL_X = 5


def _slope_r2(ys: list[float]) -> tuple[float, float]:
    n = len(ys)
    xs = list(range(n))
    mx, my = statistics.fmean(xs), statistics.fmean(ys)
    sxx = sum((x - mx) ** 2 for x in xs)
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys, strict=True))
    syy = sum((y - my) ** 2 for y in ys)
    slope = sxy / sxx
    r2 = (sxy * sxy) / (sxx * syy) if syy else 0.0
    return slope, r2


def state_at(g: dict[str, Any], day: int, base: dict[str, Any]) -> dict[str, Any]:
    """State using readings 0..day inclusive."""
    m = base["metrics"]
    tf = g["tflops"][: day + 1]
    ecc = g["ecc_corr"][: day + 1]
    ev: list[str] = []
    level_lo = m["tflops"]["lo"]
    recent = statistics.fmean(tf[-LEVEL_DAYS:])
    ecc_recent = statistics.fmean(ecc[-LEVEL_DAYS:])
    state, cls, trend = "healthy", None, None
    if ecc_recent > m["ecc_corr"]["hi"]:
        cls = "memory"
        state = "failing" if ecc_recent > ECC_FAIL_X * m["ecc_corr"]["hi"] else "degraded"
        ev.append(f"correctable ECC {round(ecc_recent)}/h over the last {LEVEL_DAYS} days "
                  f"(limit {m['ecc_corr']['hi']}/h)")
    if cls is None and recent < level_lo:
        cls, state = "silicon_perf", "degraded"
        ev.append(f"canary {recent:.1f} TFLOPS over {LEVEL_DAYS} days is below floor {level_lo}")
    if len(tf) >= TREND_WINDOW:
        slope, r2 = _slope_r2(tf[-TREND_WINDOW:])
        drop = -slope * (TREND_WINDOW - 1) / m["tflops"]["median"]
        trend = {"per_day": round(slope, 2), "r2": round(r2, 2)}
        if drop > TREND_DROP and r2 > TREND_R2:
            eta = "" if recent < level_lo else f"; floor {level_lo} reached in ~{(recent - level_lo) / abs(slope):.0f} days"
            ev.append(f"canary falling {abs(slope):.1f} TFLOPS/day for {TREND_WINDOW} days (r2 {r2:.2f}){eta}")
            if cls is None:
                cls, state = "silicon_perf", "watch"
    return {"state": state, "class": cls, "evidence": ev, "trend": trend}


def first_day(g: dict[str, Any], base: dict[str, Any], states: set[str]) -> int | None:
    for d in range(len(g["tflops"])):
        if state_at(g, d, base)["state"] in states:
            return d
    return None


def scan(fl: dict[str, Any], base: dict[str, Any]) -> dict[str, Any]:
    last = fl["days"] - 1
    rows = []
    for g in fl["gpus"]:
        s = state_at(g, last, base)
        first = first_day(g, base, {"watch", "degraded", "failing"}) if s["state"] != "healthy" else None
        level = None
        if s["state"] != "healthy":
            for d in range(fl["days"]):
                st = state_at(g, d, base)
                if st["state"] in ("degraded", "failing"):
                    level = d
                    break
        rows.append({"id": g["id"], "rack": g["rack"], **s, "tflops": g["tflops"], "ecc_corr": g["ecc_corr"],
                     "first_flag_day": first, "level_flag_day": level})
    counts = {k: sum(1 for r in rows if r["state"] == k) for k in ("healthy", "watch", "degraded", "failing")}
    return {"sku": fl["sku"], "days": fl["days"], "counts": counts, "unit": UNITS["tflops"], "gpus": rows}
