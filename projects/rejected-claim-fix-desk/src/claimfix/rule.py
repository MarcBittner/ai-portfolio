"""Which kinds may go alone, fixed before the trial was made, and a test of that rule."""

import random
from functools import lru_cache

from claimfix.kinds import NEVER_ALONE
from claimfix.stats import LIMIT, upper_limit

SIMULATED, CASES, GOOD_SHARE, BAD_SHARE, SEED = 1000, 300, 1 / 200, 1 / 25, 11


def decide(kind, drafted, wrong):
    """alone, each (a person checks each one) or too_few (to tell)."""
    if kind in NEVER_ALONE:
        return "each"
    if upper_limit(wrong, drafted) < LIMIT:
        return "alone"
    return "too_few" if wrong / drafted < LIMIT else "each"


@lru_cache(maxsize=1)
def test_the_rule():
    """Simulated kinds with a known share of wrong repairs: how often is the answer right?"""
    rng = random.Random(SEED)
    most = max(k for k in range(CASES) if upper_limit(k, CASES) < LIMIT)
    result = {}
    for label, share in (("good", GOOD_SHARE), ("bad", BAD_SHARE)):
        passed = sum(
            sum(rng.random() < share for _ in range(CASES)) <= most for _ in range(SIMULATED // 2)
        )
        result[label] = passed
    return {"simulated": SIMULATED, "cases": CASES, "good": SIMULATED // 2, "bad": SIMULATED // 2,
            "bad_let_go": result["bad"], "good_held": SIMULATED // 2 - result["good"], "most_wrong": most}
