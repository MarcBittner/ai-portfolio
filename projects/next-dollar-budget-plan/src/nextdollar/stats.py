"""Return per dollar from pairs of regions where a coin chose which one got the change.

For a candidate return theta, each pair leaves over dr - theta * ds. If theta is right, the sign of
that left-over was decided by the coin, so all sign patterns are equally likely. The range holds every
theta whose total left-over is not among the most extreme 5 percent of those patterns.
"""

import random
from dataclasses import dataclass


@dataclass(frozen=True)
class Estimate:
    point: float
    low: float
    high: float

    @property
    def shown(self):
        return self.low > 0


def p_value(theta, dr, ds):
    left = [r - theta * s for r, s in zip(dr, ds)]
    sums = [0.0]
    for x in left:
        sums = [t + x for t in sums] + [t - x for t in sums]
    seen = abs(sum(left)) - 1e-9
    return sum(1 for t in sums if abs(t) >= seen) / len(sums)


def _edge(inside, step, dr, ds):
    outside = inside + step
    while p_value(outside, dr, ds) > 0.05:
        step *= 2
        outside = inside + step
    for _ in range(40):
        mid = (inside + outside) / 2
        if p_value(mid, dr, ds) > 0.05:
            inside = mid
        else:
            outside = mid
    return inside


def estimate(dr, ds):
    """Every ds must have the same sign, which holds for one kind of test."""
    point = sum(dr) / sum(ds)
    step = abs(point) + max(abs(r / s) for r, s in zip(dr, ds))
    return Estimate(point, _edge(point, -step, dr, ds), _edge(point, step, dr, ds))


def coverage(n=500, seed=2027, pairs=10):
    """Made-up tests with a known return: how often does the 95 percent range hold it?"""
    rng = random.Random(seed)
    held = 0
    for _ in range(n):
        truth = rng.uniform(0.003, 0.012)
        dr, ds = [], []
        for _ in range(pairs):
            size = rng.uniform(1000, 6000)
            a, b = (0.08 * size + rng.gauss(0, 25) for _ in range(2))
            changed, unchanged = (a, b) if rng.random() < 0.5 else (b, a)
            extra = 0.5 * size
            dr.append(changed + truth * extra - unchanged)
            ds.append(extra)
        held += p_value(truth, dr, ds) > 0.05
    return held, n
