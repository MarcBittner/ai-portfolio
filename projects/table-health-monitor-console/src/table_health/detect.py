"""Learned normal band: per-weekday median, scaled by the robust spread of what is left over."""
from statistics import median

MIN_SCALE_FRACTION = 0.01


def threshold_for(sensitivity: float) -> float:
    """sensitivity 0 (quiet) .. 1 (noisy) maps to a z threshold of 6.0 .. 2.0."""
    s = min(max(sensitivity, 0.0), 1.0)
    return 6.0 - 4.0 * s


def weekday_baseline(values: list[float], first_weekday: int) -> list[float]:
    by_wd: dict[int, list[float]] = {}
    for i, v in enumerate(values):
        by_wd.setdefault((first_weekday + i) % 7, []).append(v)
    med = {wd: median(vs) for wd, vs in by_wd.items()}
    return [med[(first_weekday + i) % 7] for i in range(len(values))]


def band(values: list[float], first_weekday: int, sensitivity: float) -> dict:
    expected = weekday_baseline(values, first_weekday)
    resid = [v - e for v, e in zip(values, expected, strict=True)]
    center = median(resid)
    mad = median(abs(r - center) for r in resid)
    floor = MIN_SCALE_FRACTION * (median(values) or 1.0)
    scale = max(1.4826 * mad, floor)
    k = threshold_for(sensitivity)
    return {
        "expected": expected,
        "lower": [e + center - k * scale for e in expected],
        "upper": [e + center + k * scale for e in expected],
        "z": [(r - center) / scale for r in resid],
        "threshold": k,
    }


def anomalies(values: list[float], first_weekday: int, sensitivity: float) -> list[dict]:
    b = band(values, first_weekday, sensitivity)
    out = []
    for i, z in enumerate(b["z"]):
        if abs(z) > b["threshold"]:
            out.append(
                {
                    "day": i,
                    "value": values[i],
                    "expected": b["expected"][i],
                    "z": z,
                    "direction": "high" if z > 0 else "low",
                }
            )
    return out


def segment_blame(seg_values: dict[str, list[float]], first_weekday: int, day: int) -> list[dict]:
    """Share of the day's total deviation that each segment explains."""
    devs = {}
    for seg, vals in seg_values.items():
        expected = weekday_baseline(vals, first_weekday)
        delta = vals[day] - expected[day]
        devs[seg] = {"value": vals[day], "expected": expected[day], "delta": delta}
    total = sum(abs(d["delta"]) for d in devs.values()) or 1.0
    rows = [
        {"segment": s, **d, "share": abs(d["delta"]) / total} for s, d in devs.items()
    ]
    return sorted(rows, key=lambda r: -r["share"])
