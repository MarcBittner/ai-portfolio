"""Krippendorff's alpha for nominal labels, its range over redraws, and the exact binomial test."""

import random
from collections import Counter
from math import comb


def _parts(unit):
    """What one message adds: pairable labels, agreeing ordered pairs, labels by kind."""
    counts = Counter(x for x in unit if x is not None)
    m = sum(counts.values())
    if m < 2:
        return None
    agreeing = sum(n * (n - 1) for n in counts.values()) / (m - 1)
    return m, agreeing, counts


def _from_parts(parts):
    n, agreeing, kinds = 0, 0.0, Counter()
    for m, same, counts in parts:
        n += m
        agreeing += same
        kinds.update(counts)
    if not n:
        return None
    expected_differing = n * n - sum(v * v for v in kinds.values())
    if not expected_differing:
        return 1.0
    return 1 - (n - 1) * (n - agreeing) / expected_differing


def alpha(units):
    return _from_parts([p for p in map(_parts, units) if p])


def alpha_range(units, draws=1000, seed=1):
    """The middle 95 percent of alpha when the messages are redrawn with replacement."""
    parts = [p for p in map(_parts, units) if p]
    dice = random.Random(seed)
    values = sorted(_from_parts(dice.choices(parts, k=len(parts))) for _ in range(draws))
    return values[int(0.025 * draws)], values[int(0.975 * draws) - 1]


def exact_p(right_now, wrong_now):
    """Two-sided: how often chance alone would split the changed answers at least this unevenly."""
    n = right_now + wrong_now
    tail = sum(comb(n, k) for k in range(min(right_now, wrong_now) + 1))
    return min(1.0, 2 * tail / 2 ** n)
