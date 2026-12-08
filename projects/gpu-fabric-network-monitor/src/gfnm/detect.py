"""Deterministic series detectors: baseline from the first samples, robust z-score, shape."""
from __future__ import annotations

from statistics import median

BASE_N = 40
THRESH = 6.0
FLAP_RECURRING = 4


def baseline(x: list[float], n: int = BASE_N) -> tuple[float, float]:
    b = x[:n]
    med = median(b)
    mad = median(abs(v - med) for v in b)
    return med, max(1.4826 * mad, 0.002 * abs(med), 1e-3)


def _smooth(x: list[float]) -> list[float]:
    return [median(x[max(0, i - 1): i + 2]) for i in range(len(x))]


def exceed(x: list[float]) -> list[int]:
    med, sd = baseline(x)
    return [i for i, v in enumerate(x) if abs(v - med) / sd > THRESH]


def analyze_flaps(x: list[float]) -> dict:
    mins = [i for i, v in enumerate(x) if v > 0]
    base = {"baseline": 0.0, "sd": 0.0, "last": x[-1], "n": len(x)}
    if not mins:
        return {**base, "shape": "normal", "onset": None}
    return {**base, "shape": "flapping" if len(mins) >= FLAP_RECURRING else "burst", "onset": mins[0],
            "end": mins[-1], "minutes": len(mins), "total": round(sum(x)), "direction": "up", "sigma": 999.0}


def analyze(x: list[float], kind: str | None = None) -> dict:
    if kind == "flaps":
        return analyze_flaps(x)
    med, sd = baseline(x)
    raw = exceed(x)
    base = {"baseline": round(med, 3), "sd": round(sd, 4), "last": round(x[-1], 3), "n": len(x)}
    if raw and len(raw) <= 3 and not any(abs(v - med) / sd > THRESH for v in x[-5:]):
        i = raw[0]
        return {**base, "shape": "spike", "onset": i, "end": raw[-1],
                "peak": round(max(x[j] for j in raw) if x[i] > med else min(x[j] for j in raw), 3),
                "direction": "up" if x[i] > med else "down", "sigma": round(abs(x[i] - med) / sd, 1)}
    s = _smooth(x)
    an = [abs(v - med) / sd > THRESH for v in s]
    if not any(an):
        return {**base, "shape": "normal", "onset": None}
    if not an[-1]:
        first = an.index(True)
        return {**base, "shape": "excursion", "onset": first, "direction": "up" if s[first] > med else "down",
                "sigma": round(max(abs(v - med) for v in s) / sd, 1)}
    i = len(an) - 1
    while i > 0 and an[i - 1]:
        i -= 1
    level = median(x[-8:])
    shift = level - med
    t90 = next((j for j in range(i, len(s)) if abs(s[j] - med) >= 0.9 * abs(shift)), len(s) - 1)
    ramp = t90 - i
    return {**base, "shape": "step" if ramp <= 4 else "drift", "onset": i, "ramp_min": ramp,
            "direction": "up" if shift > 0 else "down", "level": round(level, 3),
            "shift": round(shift, 3), "sigma": round(abs(shift) / sd, 1)}
