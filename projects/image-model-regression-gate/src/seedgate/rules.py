"""The merge rule. No model, no I/O: numbers in, verdict out.

Each cell is one endpoint on one GPU type. For each seed both versions make a picture, and the
rule looks at how much quality the new version lost on that same seed.
"""

from dataclasses import dataclass

import numpy as np
from scipy.special import stdtrit

ROUNDS = (8, 16, 32, 64, 128)  # seeds per cell after each round
WRONG_PASS = 0.01  # aimed at, per cell, for a loss exactly on the limit; error_rates.py measures it
WRONG_BLOCK = 0.05  # chance per pull request of blocking any cell that sits on the limit
RANGE_LIMIT = 0.8  # share of the number format's range a picture may use
LEAST_SKEW = 2.0  # a change hurts a few pictures a lot; eight seeds often show none of those yet
SMALLEST_SPREAD = 0.1  # points; stops a few identical results from looking like certainty


@dataclass(frozen=True)
class Verdict:
    state: str  # "pass", "block" or "more"
    reason: str  # "quality", "broken", "range", "limit" or "seeds"
    n: int
    loss: float | None  # mean points lost, over seeds where both pictures are whole
    low: float | None  # the loss is at least this, when we are ready to block
    high: float | None  # the loss is at most this, when we are ready to pass
    broken: int
    range_used: float


def bounds(losses, cells):
    """Mean loss with the two one-sided limits the verdict uses, along the last axis.

    Looking after each round gives chance several tries, so both error rates are split over the
    rounds, and the blocking one over the cells of the pull request as well. The upper limit has
    the skewness term of Chen (1995): a plain t interval passes lopsided losses too easily.
    """
    x = np.asarray(losses, float)
    n = x.shape[-1]
    mean = x.mean(-1)
    spread = np.maximum(x.std(-1, ddof=1), SMALLEST_SPREAD)
    err = spread / np.sqrt(n)
    lopsided = ((x - mean[..., None]) ** 3).mean(-1) / spread**3
    skew = np.maximum(lopsided * n / max(n - 2, 1), LEAST_SKEW)
    t_pass = stdtrit(n - 1, 1 - WRONG_PASS / len(ROUNDS))
    t_block = stdtrit(n - 1, 1 - WRONG_BLOCK / (len(ROUNDS) * cells))
    high = mean + err * (t_pass + skew * (1 + 2 * t_pass**2) / (6 * np.sqrt(n)))
    return mean, mean - t_block * err, high


def judge(old, new, allowed_loss, cells, broken_again=None, range_used=0.0):
    """old and new: quality per seed, None for a broken picture (NaN, black).

    broken_again: for each seed, whether a second run of the new version broke too. A break that
    does not repeat is a runner fault, not the change; the seed is left out.
    """
    n = len(new)
    again = broken_again if broken_again is not None else [q is None for q in new]
    broken = sum(1 for o, q, a in zip(old, new, again, strict=True) if q is None and a and o is not None)
    losses = [o - q for o, q in zip(old, new, strict=True) if o is not None and q is not None]
    mean = low = high = None
    if len(losses) >= 2:
        mean, low, high = map(float, bounds(losses, cells))
    result = lambda state, reason: Verdict(state, reason, n, mean, low, high, broken, range_used)
    if broken:
        return result("block", "broken")
    if range_used >= RANGE_LIMIT:
        return result("block", "range")
    if len(losses) < ROUNDS[0]:
        return result("more", "seeds")
    if low > allowed_loss:
        return result("block", "quality")
    if high <= allowed_loss:
        return result("pass", "quality")
    return result("more", "limit" if n >= ROUNDS[-1] else "seeds")


def next_round(n):
    """Seeds per cell after one more round, or None when the last round is done."""
    return next((r for r in ROUNDS if r > n), None)


def overall(states):
    states = list(states)
    if "block" in states:
        return "block"
    return "more" if "more" in states else "pass"
