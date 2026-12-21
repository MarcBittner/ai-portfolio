import math


def percentile(xs: list[float], q: float) -> float:
    s = sorted(xs)
    if not s:
        return 0.0
    k = (len(s) - 1) * q
    lo, hi = math.floor(k), math.ceil(k)
    return s[lo] + (s[hi] - s[lo]) * (k - lo)


def median(xs: list[float]) -> float:
    return percentile(xs, 0.5)


def mad(xs: list[float]) -> float:
    m = median(xs)
    return 1.4826 * median([abs(x - m) for x in xs])


def compare(base_p95: list[float], cand_p95: list[float], min_change: float = 0.2) -> dict:
    """Verdict from repeated A/B runs: a change counts only if it is large and outside the noise."""
    b, c = median(base_p95), median(cand_p95)
    change = (c - b) / b if b else 0.0
    noise = max(mad(base_p95), 0.02 * b, 1e-9)
    z = (c - b) / noise
    if change >= min_change and z >= 3:
        verdict = "fail"
    elif change >= 0.05 and z < 3:
        verdict = "inconclusive"
    elif change <= -min_change and z <= -3:
        verdict = "faster"
    else:
        verdict = "pass"
    return {
        "verdict": verdict,
        "base_p95_ms": round(b, 3),
        "cand_p95_ms": round(c, 3),
        "change_pct": round(change * 100, 1),
        "noise_ms": round(noise, 3),
        "z": round(z, 1),
    }


def knee(points: list[dict]) -> dict | None:
    """First concurrency where p95 more than doubles relative to the lowest concurrency."""
    if not points:
        return None
    base = points[0]["p95_ms"]
    for p in points[1:]:
        if p["p95_ms"] > 2 * base:
            return p
    return None
