"""Since when? A plain search for the day that splits the daily differences best.

Two shapes are tried for every day: a jump, and a slow creep from that day on. The earliest day is
the early end of the days found when the leftovers of the best fit are drawn again in blocks.
"""

from dataclasses import dataclass

import numpy as np

BLOCK_DAYS = 10
DRAWS = 400
EARLY_QUANTILE = 0.025


@dataclass
class Found:
    day: int  # first day of the period on which something was wrong
    earliest: int
    latest: int
    shape: str  # "jump" or "creep"
    size: float  # % of nominal at its largest
    strength: float


@dataclass
class Verdict:
    kind: str  # "found", "check_piece_changed" or "cannot_tell"
    start: Found | None = None


def _shapes(base_days: int, days: int) -> np.ndarray:
    """One row per (shape, start day): what a change of size 1 would look like."""
    t = np.arange(days)
    jumps = np.array([(t >= k).astype(float) for k in range(days - 5)])
    creeps = np.array([np.clip(t - k + 1, 0, None) / (days - k) for k in range(days - 5)])
    shapes = np.vstack([jumps, creeps])
    return np.hstack([np.zeros((len(shapes), base_days)), shapes])


def _fit(y: np.ndarray, shapes: np.ndarray, norms: np.ndarray, signed: bool):
    """Best shape and start for each row of y (one series per row)."""
    dot = y @ shapes.T
    if not signed:
        dot = np.clip(dot, 0, None)  # a gauge found reading low can only have moved down
    gain = dot**2 / norms
    best = gain.argmax(axis=1)
    rows = np.arange(len(y))
    return best, dot[rows, best] / norms[best], gain[rows, best]


def find(base: np.ndarray, period: np.ndarray, *, signed: bool = False, seed: int = 1) -> Found:
    """The best start of a fall (or, signed, of any change) in `period`, judged against `base`."""
    level = base.mean()
    y = np.concatenate([base, period]) - level
    if not signed:
        y = -y  # a fall in the readings counts as positive
    shapes = _shapes(len(base), len(period))
    norms = (shapes**2).sum(axis=1)
    half = len(shapes) // 2
    best, size, gain = _fit(y[None, :], shapes, norms, signed)
    fit = size[0] * shapes[best[0]]
    left = y - fit

    rng = np.random.default_rng(seed)
    blocks = len(y) // BLOCK_DAYS + 1
    starts = rng.integers(0, len(y) - BLOCK_DAYS + 1, (DRAWS, blocks))
    index = (starts[:, :, None] + np.arange(BLOCK_DAYS)).reshape(DRAWS, -1)[:, : len(y)]
    again, _, _ = _fit(fit + left[index], shapes, norms, signed)
    days = again % half

    day = int(best[0] % half)
    return Found(
        day=day,
        earliest=min(day, int(np.quantile(days, EARLY_QUANTILE, method="lower"))),
        latest=max(day, int(np.quantile(days, 1 - EARLY_QUANTILE, method="higher"))),
        shape="jump" if best[0] < half else "creep",
        size=float(abs(size[0])),
        strength=float(gain[0] / base.var(ddof=1)),
    )


def judge(diff_base, diff, common_base, common, clear: float) -> Verdict:
    """`clear` is the strength above which a start counts as clear; it is set on practice cases."""
    own = find(diff_base, diff)
    if own.strength > clear:
        return Verdict("found", own)
    everyone = find(common_base, common, signed=True)
    if everyone.strength > clear:
        return Verdict("check_piece_changed", everyone)
    return Verdict("cannot_tell")
