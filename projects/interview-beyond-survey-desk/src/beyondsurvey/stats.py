"""Weighted shares from interviews nested in people, with intervals that stay between 0 and 1."""
from __future__ import annotations

from collections import defaultdict
from collections.abc import Hashable, Iterable
from dataclasses import dataclass
from math import sqrt
from statistics import NormalDist


@dataclass(frozen=True)
class Share:
    p: float
    se: float
    n: int
    people: int
    n_eff: float
    lo: float
    hi: float


def z_for(tests: int) -> float:
    """Two-sided 95 percent, shared out over the number of findings tested (Bonferroni)."""
    return NormalDist().inv_cdf(1 - 0.05 / (2 * max(tests, 1)))


def wilson(p: float, n: float, z: float) -> tuple[float, float]:
    mid = p + z * z / (2 * n)
    half = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    scale = 1 + z * z / n
    return max(0.0, (mid - half) / scale), min(1.0, (mid + half) / scale)


def bar(floor: float, n: float, z: float) -> float:
    """The smallest share whose Wilson lower limit reaches the floor: Wilson's formula turned round."""
    return floor + z * sqrt(floor * (1 - floor) / n)


def share(rows: Iterable[tuple[Hashable, float, int]], z: float) -> Share | None:
    """rows are (person, weight, 0 or 1). The variance is taken between people, not between interviews."""
    rows = list(rows)
    total = sum(w for _, w, _ in rows)
    if total <= 0:
        return None
    p = sum(w * y for _, w, y in rows) / total
    resid: dict[Hashable, float] = defaultdict(float)
    mass: dict[Hashable, float] = defaultdict(float)
    for who, w, y in rows:
        resid[who] += w * (y - p)
        mass[who] += w
    g = len(resid)
    if g < 2:
        return None
    var = g / (g - 1) * sum(r * r for r in resid.values()) / total ** 2
    if var > 0 and 0 < p < 1:
        n_eff = min(p * (1 - p) / var, len(rows))
    else:  # nobody or everybody: no spread to measure, so count people, less the unequal weights
        n_eff = total ** 2 / sum(m * m for m in mass.values())
    lo, hi = wilson(p, n_eff, z)
    return Share(p, sqrt(var), len(rows), g, n_eff, lo, hi)


def newcombe(p1: float, lo1: float, hi1: float, p2: float, lo2: float, hi2: float) -> tuple[float, float]:
    """Interval for p1 - p2 when the two groups share no people."""
    d = p1 - p2
    return d - sqrt((p1 - lo1) ** 2 + (hi2 - p2) ** 2), d + sqrt((hi1 - p1) ** 2 + (p2 - lo2) ** 2)
