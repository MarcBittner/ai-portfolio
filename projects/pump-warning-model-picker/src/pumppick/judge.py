"""The rule: thresholds, ranges, who meets the limits, who wins, and what would have to give."""

import math

import numpy as np

AHEAD = 3


def wilson(k, n, z=1.96):
    p = k / n
    mid = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return max(mid - half, 0.0), min(mid + half, 1.0)


def threshold_for(score, quiet, pump_weeks, fleet, limit):
    """Lowest warning threshold whose false alarms a week, fleet-wide, stay within the limit."""
    false = np.sort(score[quiet])[::-1]
    allowed = int(limit * pump_weeks / fleet)
    if allowed >= len(false):
        return 0.0
    return float(np.nextafter(false[allowed], np.inf))


def seen_failures(flag, pump, day, fails):
    warned = set(zip(pump[flag].tolist(), day[flag].tolist()))
    return sum(any((p, d - back) in warned for back in range(1, AHEAD + 1)) for p, d in fails)


def misses(model, limits):
    out = []
    if model["alarms"] > limits["alarms"]:
        out.append("alarms")
    if model["seen"] < limits["seen"]:
        out.append("seen")
    if model["ms"] > limits["ms"]:
        out.append("ms")
    return out


def decide(table, limits):
    """`table` maps each false-alarm limit to the models as measured with that limit's thresholds."""
    models = table[limits["alarms"]]
    passing = [m for m in models if not misses(m, limits)]
    if passing:
        best = max(passing, key=lambda m: (m["seen"], -m["order"]))
        tied = sorted(
            (m for m in passing
             if m["seen_hi"] >= best["seen_lo"] and m["seen_lo"] <= best["seen_hi"]),
            key=lambda m: m["order"],
        )
        tie = [m["key"] for m in tied] if len(tied) > 1 else []
        return {"pick": tied[0]["key"], "best": best["key"], "tie": tie, "gives": []}

    gives = []
    for wider in sorted(a for a in table if a > limits["alarms"]):
        if any(not misses(m, limits | {"alarms": wider}) for m in table[wider]):
            gives.append({"limit": "alarms", "to": wider})
            break
    seen = [m["seen"] for m in models if set(misses(m, limits)) <= {"seen"}]
    if seen and int(max(seen)) >= 1:
        gives.append({"limit": "seen", "to": int(max(seen))})
    slow = [m["ms"] for m in models if set(misses(m, limits)) <= {"ms"}]
    if slow:
        gives.append({"limit": "ms", "to": math.ceil(round(min(slow) * 20, 6)) / 20})
    return {"pick": None, "best": None, "tie": [], "gives": gives}
