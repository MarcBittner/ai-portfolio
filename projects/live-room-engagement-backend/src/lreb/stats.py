"""Significance helpers. wilson() and the seeded bootstrap come from prototype-ab-significance-lab;
the paired McNemar test is replaced by an unpaired two-proportion test because experiment arms are different users."""

from __future__ import annotations

import math
import random
from statistics import NormalDist

_N = NormalDist()


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def two_proportion(k_a: int, n_a: int, k_b: int, n_b: int) -> dict:
    pa, pb = k_a / n_a, k_b / n_b
    pool = (k_a + k_b) / (n_a + n_b)
    se0 = math.sqrt(pool * (1 - pool) * (1 / n_a + 1 / n_b))
    z = (pb - pa) / se0 if se0 else 0.0
    p = 2 * (1 - _N.cdf(abs(z)))
    se = math.sqrt(pa * (1 - pa) / n_a + pb * (1 - pb) / n_b)
    d = pb - pa
    return {"diff": d, "diff_ci": (d - 1.96 * se, d + 1.96 * se), "z": z, "p_value": p}


def bootstrap_diff(k_a: int, n_a: int, k_b: int, n_b: int, reps: int = 1000, seed: int = 7) -> tuple[float, float]:
    """Seeded percentile interval for the rate difference from resampled arm rates (parametric)."""
    rng = random.Random(seed)
    sa, sb = math.sqrt(k_a / n_a * (1 - k_a / n_a) / n_a), math.sqrt(k_b / n_b * (1 - k_b / n_b) / n_b)
    ds = sorted(rng.gauss(k_b / n_b, sb) - rng.gauss(k_a / n_a, sa) for _ in range(reps))
    return (ds[int(0.025 * reps)], ds[int(0.975 * reps) - 1])


def n_per_arm(p_a: float, p_b: float, alpha: float = 0.05, power: float = 0.8) -> int | None:
    d = p_b - p_a
    if d == 0:
        return None
    za, zb = _N.inv_cdf(1 - alpha / 2), _N.inv_cdf(power)
    pbar = (p_a + p_b) / 2
    num = (za * math.sqrt(2 * pbar * (1 - pbar)) + zb * math.sqrt(p_a * (1 - p_a) + p_b * (1 - p_b))) ** 2
    return math.ceil(num / (d * d))


def srm_p_value(n_a: int, n_b: int) -> float:
    """Sample-ratio-mismatch check against an intended 50/50 split (chi-square, 1 df)."""
    e = (n_a + n_b) / 2
    chi = ((n_a - e) ** 2 + (n_b - e) ** 2) / e
    return 2 * (1 - _N.cdf(math.sqrt(chi)))
