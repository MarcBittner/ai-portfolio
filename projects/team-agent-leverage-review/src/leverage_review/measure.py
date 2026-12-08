"""Per-engineer measurement. Deterministic: the bootstrap is seeded from the engineer id."""

import math
import random
import statistics
import zlib

MIN_ARM = 6
RESAMPLES = 600

VERDICTS = {
    "SAVES": "Assisted work is measurably faster, and the saving survives rework.",
    "REWORK_OFFSET": "Assisted PRs merge faster, but follow-up fixes cancel the saving.",
    "NO_CHANGE": "No clear time difference between assisted and plain PRs.",
    "TOO_LITTLE": "Not enough PRs in one arm to say anything. No verdict.",
}


def _adjusted(pr: dict) -> float:
    return pr["cycle_h"] + pr["fix_h"]


def _ratio_ci(assisted: list[float], plain: list[float], rng: random.Random):
    """Median(assisted)/median(plain) with a 95% bootstrap interval."""
    point = statistics.median(assisted) / statistics.median(plain)
    out = []
    for _ in range(RESAMPLES):
        a = statistics.median(rng.choices(assisted, k=len(assisted)))
        b = statistics.median(rng.choices(plain, k=len(plain)))
        out.append(a / b)
    out.sort()
    return point, out[int(0.025 * RESAMPLES)], out[int(0.975 * RESAMPLES) - 1]


def _pct(ratio: float) -> int:
    return round((1 - ratio) * 100)


def measure(uid: str, prs: list[dict], claimed_pct: int) -> dict:
    mine = [p for p in prs if p["uid"] == uid]
    a = [p for p in mine if p["assisted"]]
    b = [p for p in mine if not p["assisted"]]
    res = {
        "uid": uid,
        "n": len(mine),
        "n_assisted": len(a),
        "n_plain": len(b),
        "claimed_pct": claimed_pct,
    }
    if len(a) < MIN_ARM or len(b) < MIN_ARM:
        return {**res, "verdict": "TOO_LITTLE", "reason": VERDICTS["TOO_LITTLE"]}
    rng = random.Random(zlib.crc32(uid.encode()))
    raw, raw_lo, raw_hi = _ratio_ci([p["cycle_h"] for p in a], [p["cycle_h"] for p in b], rng)
    adj, adj_lo, adj_hi = _ratio_ci([_adjusted(p) for p in a], [_adjusted(p) for p in b], rng)
    if adj_hi < 1:
        verdict = "SAVES"
    elif raw_hi < 1:
        verdict = "REWORK_OFFSET"
    else:
        verdict = "NO_CHANGE"
    fix_a = sum(p["fix_h"] > 0 for p in a) / len(a)
    fix_b = sum(p["fix_h"] > 0 for p in b) / len(b)
    tests_a = sum(p["tests_added"] for p in a) / len(a)
    tests_b = sum(p["tests_added"] for p in b) / len(b)
    return {
        **res,
        "verdict": verdict,
        "reason": VERDICTS[verdict],
        "median_assisted_h": statistics.median(p["cycle_h"] for p in a),
        "median_plain_h": statistics.median(p["cycle_h"] for p in b),
        "raw_saving_pct": _pct(raw),
        "adjusted_saving_pct": _pct(adj),
        "adjusted_ci_pct": [_pct(adj_hi), _pct(adj_lo)],
        "fix_rate_assisted_pct": round(fix_a * 100),
        "fix_rate_plain_pct": round(fix_b * 100),
        "tests_assisted_pct": round(tests_a * 100),
        "tests_plain_pct": round(tests_b * 100),
        "tests_dropping": tests_b - tests_a >= 0.25,
        "claim_gap_pct": claimed_pct - _pct(adj),
        "claim_holds": claimed_pct <= _pct(adj_lo),
    }


def team_total(rows: list[dict]) -> dict:
    ok = [r for r in rows if r["verdict"] != "TOO_LITTLE"]
    hours = math.fsum(
        (r["median_plain_h"] - r["median_assisted_h"]) * r["n_assisted"]
        for r in ok
        if r["verdict"] == "SAVES"
    )
    return {
        "engineers_measured": len(ok),
        "engineers_abstained": len(rows) - len(ok),
        "claimed_avg_pct": round(math.fsum(r["claimed_pct"] for r in ok) / len(ok)) if ok else 0,
        "measured_avg_pct": round(math.fsum(r["adjusted_saving_pct"] for r in ok) / len(ok))
        if ok
        else 0,
        "saved_hours_where_proven": round(hours),
    }
