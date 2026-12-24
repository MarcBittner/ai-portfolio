"""Replays the ledger in date order: predict each test from earlier ones only, then compare with what happened."""
import math
import re
from dataclasses import dataclass

import numpy as np

from .learn import Z80, Learner, Rules, judge, win_library
from .ledger import Test

LAST = 60
MIN_SCORED = 20
MAX_BIAS = 1.5
METHODS = {"learner": "This learner", "library": "Average of past winners", "average": "Average of every test",
           "zero": "Always say 0%"}


@dataclass
class Scored:
    test: Test
    actual: float
    guesses: dict[str, float]
    low: float
    high: float
    borrowed: list[str]


def replay(tests: list[Test], rules: Rules) -> list[Scored]:
    # The answers it is scored on are always clean tests, whatever rules the learner itself uses.
    clean = [t for t in tests if judge(t, t.store, Rules()).used]
    out = []
    for t in sorted(clean, key=lambda t: (t.ended, t.test_id))[-LAST:]:
        past = [p for p in tests if p.ended < t.ended]
        e = Learner(past, rules).estimate(t.play, t.store, t.vertical)
        same = [math.expm1(p.y) for p in past if p.play == t.play and p.readable]
        sd = math.sqrt(e.var + t.v)
        out.append(Scored(
            t, math.expm1(t.y),
            {"learner": e.uplift, "library": win_library(past, t.play).uplift,
             "average": sum(same) / len(same) if same else 0.0, "zero": 0.0},
            math.expm1(e.mean - Z80 * sd), math.expm1(e.mean + Z80 * sd),
            [c.test.test_id for c in e.contributions if not c.test.shared and c.test.store != t.store]))
    return out


def decide(scored: list[Scored]) -> dict:
    n = len(scored)
    if n < MIN_SCORED:
        return {"verdict": "too_little", "scored": n, "checks": [], "methods": [], "rows": [],
                "text": f"Only {n} clean tests to replay. The check needs {MIN_SCORED}."}
    miss = {m: np.array([abs(s.guesses[m] - s.actual) for s in scored]) * 100 for m in METHODS}
    bias = {m: float(np.mean([s.guesses[m] - s.actual for s in scored])) * 100 for m in METHODS}
    rival = min((m for m in METHODS if m != "learner"), key=lambda m: miss[m].mean())
    diff = miss["learner"] - miss[rival]
    draws = diff[np.random.default_rng(7).integers(0, n, (4000, n))].mean(axis=1)
    lo, hi = (float(x) for x in np.quantile(draws, [.05, .95]))
    inside = sum(s.low <= s.actual <= s.high for s in scored)
    slack = 2 * math.sqrt(n * .8 * .2)
    leaks = sum(bool(s.borrowed) for s in scored)
    name = METHODS[rival]
    beats = "pass" if hi < 0 else "fail" if lo > 0 else "open"
    checks = [
        {"name": "Closer than the best simple method", "state": beats,
         "detail": f"{miss['learner'].mean():.2f} points off on average, against {miss[rival].mean():.2f} for "
                   f"\"{name}\". The gap is {diff.mean():+.2f}, with a 90% range of {lo:+.2f} to {hi:+.2f}."},
        {"name": "Its 80% ranges hold", "state": "pass" if abs(inside - .8 * n) <= slack else "fail",
         "detail": f"{inside} of {n} results fell inside. {math.ceil(.8 * n - slack)} to "
                   f"{min(n, math.floor(.8 * n + slack))} is what an honest 80% range gives."},
        {"name": "It does not over-promise", "state": "pass" if bias["learner"] <= MAX_BIAS else "fail",
         "detail": f"Promised minus delivered is {bias['learner']:+.2f} points on average. "
                   f"The limit is +{MAX_BIAS}. Averaging past winners is at {bias['library']:+.2f}."},
        {"name": "No store's private test reached another store", "state": "pass" if not leaks else "fail",
         "detail": f"{leaks} of {n} predictions used a test whose store said no."},
    ]
    for c in checks:
        c["detail"] = re.sub(r"(?<!\w)-(?=\d)", "−", c["detail"])
    states = {c["state"] for c in checks}
    verdict = "blocked" if "fail" in states else "shadow" if "open" in states else "release"
    failed = [c["name"] for c in checks if c["state"] == "fail"]
    text = {"blocked": f"{len(failed)} of 4 checks failed: {'; '.join(failed)}.",
            "shadow": "Run it silently beside the old method. It looks better, but the gap could still be luck.",
            "release": "All four checks are met."}[verdict]
    return {"verdict": verdict, "scored": n, "text": text, "checks": checks,
            "methods": [{"name": METHODS[m], "miss": float(miss[m].mean()), "bias": bias[m]} for m in METHODS],
            "rows": [{"test_id": s.test.test_id, "store": s.test.store, "play": s.test.play, "actual": s.actual,
                      "library": s.guesses["library"], "learner": s.guesses["learner"], "low": s.low, "high": s.high,
                      "inside": s.low <= s.actual <= s.high} for s in scored]}
