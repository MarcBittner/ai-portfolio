"""Change-point classification of one series against its first 30 samples."""
from __future__ import annotations

import statistics

BASE = 30


def analyze(series: list[float], sd_floor: float) -> dict:
    base = statistics.fmean(series[:BASE])
    sd = max(statistics.pstdev(series[:BASE]), sd_floor, 1e-6)
    k = 4 * sd
    onset = next((i for i in range(BASE, len(series)) if abs(series[i] - base) > k), None)
    if onset is None:
        return {"shape": "normal", "baseline": round(base, 3), "sd": round(sd, 3), "onset": None}
    sign = 1 if series[onset] > base else -1
    end = onset
    while end + 1 < len(series) and abs(series[end + 1] - base) > k and (series[end + 1] > base) == (sign > 0):
        end += 1
    run = end - onset + 1
    level = statistics.fmean(series[-10:])
    recovered = abs(level - base) < 2 * sd
    out = {"baseline": round(base, 3), "sd": round(sd, 3), "direction": "up" if sign > 0 else "down",
           "peak": round(max(series[onset:end + 1], key=lambda v: abs(v - base)), 3), "end": end}
    if recovered and run <= 3:
        shape = "spike"
    elif recovered:
        shape = "transient"
    else:
        shift = level - base
        early = statistics.fmean(series[onset:onset + 3]) - base
        shape = "step" if abs(early) >= 0.6 * abs(shift) else "drift"
        out["level"] = round(level, 3)
        out["shift"] = round(shift, 3)
        if shape == "drift":
            while onset > BASE and abs(series[onset - 1] - base) > 1.5 * sd:
                onset -= 1
    sigma = abs(out["peak"] - base) / sd
    return {**out, "shape": shape, "onset": onset, "sigma": round(sigma, 1)}


def sustained(f: dict) -> bool:
    return f["shape"] in ("step", "drift", "transient")
