"""Share of relevant documents found, by the formula of the validation protocol named in the README."""

from dataclasses import dataclass

import numpy as np

LEVEL = 0.95


@dataclass
class Estimate:
    share: float
    low: float
    high: float


def share(parts: list[tuple[int, int, int]]) -> float:
    """parts: (size, sampled, relevant in sample) for found, read and not relevant, not read."""
    found, wrong, unread = (size * hit / n if n else 0.0 for size, n, hit in parts)
    total = found + wrong + unread
    return found / total if total else 0.0


def estimate(parts: list[tuple[int, int, int]], draws: int = 4000, seed: int = 11) -> Estimate:
    """Stratified bootstrap without replacement: each part is redrawn from a part shaped like its sample.

    A part that was taken whole has no uncertainty, which drawing all of it gives by itself.
    """
    rng = np.random.default_rng(seed)
    scaled = []
    for size, n, hit in parts:
        if not n:
            scaled.append(np.zeros(draws))
            continue
        good = round(size * hit / n)
        scaled.append(rng.hypergeometric(good, size - good, n, draws) * (size / n))
    found, wrong, unread = scaled
    total = found + wrong + unread
    ratios = np.divide(found, total, out=np.zeros(draws), where=total > 0)
    low, high = np.quantile(ratios, [(1 - LEVEL) / 2, (1 + LEVEL) / 2])
    return Estimate(share(parts), float(low), float(high))
