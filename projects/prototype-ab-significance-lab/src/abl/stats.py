"""Paired comparison of two classifiers scored on the same cases. Standard library only."""

from __future__ import annotations

import math
import random
from statistics import NormalDist


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def mcnemar_exact(b: int, c: int) -> float:
    """Two-sided exact p-value for b vs c discordant pairs under a fair coin."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / 2**n
    return min(1.0, 2 * tail)


def paired_bootstrap(a_ok: list[bool], b_ok: list[bool], reps: int = 2000, seed: int = 7) -> tuple[float, float]:
    """95% interval for accuracy(B) - accuracy(A), resampling cases."""
    n = len(a_ok)
    diffs = [int(b) - int(a) for a, b in zip(a_ok, b_ok, strict=True)]
    rng = random.Random(seed)
    means = sorted(sum(rng.choices(diffs, k=n)) / n for _ in range(reps))
    return (means[int(0.025 * reps)], means[int(0.975 * reps) - 1])


def cases_needed(p_a_only: float, p_b_only: float, alpha: float = 0.05, power: float = 0.8) -> int | None:
    """Paired sample size (McNemar, normal approximation) to confirm an observed split of disagreements."""
    psi, delta = p_a_only + p_b_only, p_b_only - p_a_only
    if delta == 0:
        return None
    nd = NormalDist()
    za, zb = nd.inv_cdf(1 - alpha / 2), nd.inv_cdf(power)
    return math.ceil((za * math.sqrt(psi) + zb * math.sqrt(psi - delta * delta)) ** 2 / (delta * delta))


def compare(a_ok: list[bool], b_ok: list[bool], reps: int = 2000) -> dict:
    n = len(a_ok)
    only_a = sum(1 for a, b in zip(a_ok, b_ok, strict=True) if a and not b)
    only_b = sum(1 for a, b in zip(a_ok, b_ok, strict=True) if b and not a)
    ka, kb = sum(a_ok), sum(b_ok)
    p = mcnemar_exact(only_a, only_b)
    lo, hi = paired_bootstrap(a_ok, b_ok, reps)
    need = cases_needed(only_a / n, only_b / n) if n else None
    if p < 0.05 and lo > 0:
        verdict = "B is better"
    elif p < 0.05 and hi < 0:
        verdict = "A is better"
    else:
        verdict = "no significant difference"
    return {
        "n": n, "acc_a": ka / n, "acc_b": kb / n, "ci_a": wilson(ka, n), "ci_b": wilson(kb, n),
        "only_a": only_a, "only_b": only_b, "p_value": p, "diff": (kb - ka) / n,
        "diff_ci": (lo, hi), "cases_needed": need, "verdict": verdict,
    }
