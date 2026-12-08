"""Per-minute canary telemetry (synthetic) and the multi-window burn-rate gate over it."""

from __future__ import annotations

import random
from math import fsum

SLOS = {
    "availability": {"label": "Requests that succeed", "objective": 0.999, "base": 0.0003},
    "latency": {"label": "Answers starting under 2 s", "objective": 0.99, "base": 0.004},
    "task_success": {"label": "Agent tasks completed correctly", "objective": 0.97, "base": 0.012},
}
LONG, SHORT = 30, 5
ABORT_BURN, PAGE_BURN = 6.0, 14.4
STEPS = [(0, 10), (20, 50), (40, 100)]
MINUTES = 60
REQUESTS_PER_MINUTE = 1200


def weight(minute: int) -> int:
    return next(w for start, w in reversed(STEPS) if minute >= start) if minute >= 0 else 0


def series(fault: str, seed: int = 11) -> dict[str, list[float]]:
    """Bad-event ratio per minute from -LONG (warm-up, healthy) to MINUTES."""
    rng = random.Random(f"{fault}:{seed}")
    out = {k: [v["base"] * rng.uniform(0.6, 1.4) for _ in range(LONG + MINUTES)] for k, v in SLOS.items()}

    def put(slo: str, start: int, end: int, ratio: float) -> None:
        for m in range(start, end):
            out[slo][LONG + m] = ratio * rng.uniform(0.85, 1.15)

    if fault == "quality":
        put("task_success", 2, MINUTES, 0.36)
    elif fault == "blip":
        put("availability", 8, 11, 0.017)
    elif fault == "errors":
        put("availability", 22, MINUTES, 0.09)
    elif fault == "latency":
        put("latency", 5, MINUTES, 0.13)
    elif fault != "none":
        raise ValueError(f"unknown fault {fault}")
    return out


def burn(values: list[float], end: int, window: int, objective: float) -> float:
    cut = values[max(0, end - window + 1): end + 1]
    return fsum(cut) / len(cut) / (1 - objective)


def evaluate(data: dict[str, list[float]]) -> dict:
    peaks = {k: {"long": 0.0, "short": 0.0} for k in SLOS}
    trip = None
    blips = []
    for minute in range(MINUTES):
        for key, slo in SLOS.items():
            long = burn(data[key], LONG + minute, LONG, slo["objective"])
            short = burn(data[key], LONG + minute, SHORT, slo["objective"])
            peaks[key] = {"long": max(peaks[key]["long"], long), "short": max(peaks[key]["short"], short)}
            if short >= ABORT_BURN and long < ABORT_BURN and key not in blips:
                blips.append(key)
            if trip is None and long >= ABORT_BURN and short >= ABORT_BURN:
                trip = {"slo": key, "label": slo["label"], "minute": minute, "weight": weight(minute),
                        "long": round(long, 1), "short": round(short, 1), "page": min(long, short) >= PAGE_BURN}
        if trip:
            break
    return {"trip": trip, "peaks": {k: {w: round(v, 1) for w, v in p.items()} for k, p in peaks.items()},
            "short_only": [k for k in blips if not trip or k != trip["slo"]]}


def bad_requests(data: dict[str, list[float]], slo: str, stop: int | None) -> tuple[int, int]:
    """Bad requests above normal: with the gate stopping at `stop`, and shipping straight to 100%."""
    base = SLOS[slo]["base"]
    extra = [max(0.0, data[slo][LONG + m] - base * 1.5) * REQUESTS_PER_MINUTE for m in range(MINUTES)]
    end = MINUTES if stop is None else stop + 1
    return round(fsum(extra[m] * weight(m) / 100 for m in range(end))), round(fsum(extra))


def rollout(release: dict) -> dict:
    data = series(release["fault"])
    res = evaluate(data)
    trip = res["trip"]
    if trip is None:
        decision = "promote"
        why = "No objective burned fast enough in both windows. Traffic went 10%, 50%, 100%."
        if res["short_only"]:
            why += " A short spike lit the 5-minute window only, so nothing was rolled back."
    else:
        decision = "hold-for-customer" if release["target"] == "customer-managed" else "rollback"
        why = (f"The error budget for \"{trip['label'].lower()}\" burned {trip['long']}x over {LONG} minutes and {trip['short']}x over {SHORT} minutes "
               f"at minute {trip['minute']} with {trip['weight']}% of traffic on the new version.")
        if decision == "hold-for-customer":
            why += " The cluster is the customer's, so nothing syncs until their change window is recorded."
    gated, full = bad_requests(data, trip["slo"] if trip else "availability", trip["minute"] if trip else None)
    chart = {k: [round(burn(v, LONG + m, SHORT, SLOS[k]["objective"]), 2) for m in range(MINUTES)] for k, v in data.items()}
    return {"decision": decision, "why": why, "bad_requests_gated": gated, "bad_requests_all_at_once": full,
            "chart": chart, "stopped_at": trip["minute"] if trip else None, **res,
            "slos": {k: {"label": v["label"], "objective": v["objective"]} for k, v in SLOS.items()}}
