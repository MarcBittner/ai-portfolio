"""Exact one-sided Clopper-Pearson upper limit, from the standard library."""

import math

CONFIDENCE = 0.95
LIMIT = 0.02


def _cdf(k, n, p):
    """P(X <= k) for X ~ Binomial(n, p), 0 < p < 1."""
    log_p, log_q = math.log(p), math.log1p(-p)
    top = math.lgamma(n + 1)
    return sum(
        math.exp(top - math.lgamma(i + 1) - math.lgamma(n - i + 1) + i * log_p + (n - i) * log_q)
        for i in range(k + 1)
    )


def upper_limit(wrong, cases, confidence=CONFIDENCE):
    """The largest share of wrong repairs still compatible with what was seen."""
    if wrong >= cases:
        return 1.0
    low, high = 0.0, 1.0
    for _ in range(60):
        mid = (low + high) / 2
        if _cdf(wrong, cases, mid) > 1 - confidence:
            low = mid
        else:
            high = mid
    return high


def clean_cases_needed(wrong, cases, limit=LIMIT):
    """How many more cases without a mistake bring the upper limit under the line."""
    more = 0
    while cases + more == 0 or upper_limit(wrong, cases + more) >= limit:
        more += 1
    return more
