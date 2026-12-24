"""What the bill does when jobs stop or run less often. Every saving is a replay of the bill, not a share of it."""
import numpy as np

CREDITS = {"XSMALL": 1, "SMALL": 2, "MEDIUM": 4, "LARGE": 8, "XLARGE": 16, "2XLARGE": 32, "XXLARGE": 32,
           "3XLARGE": 64, "XXXLARGE": 64, "4XLARGE": 128, "5XLARGE": 256, "6XLARGE": 512}
MINIMUM_SECONDS = 60
SAME_RUN_SECONDS = 60  # one build is often several statements, a moment apart


def sessions(start: np.ndarray, end: np.ndarray, suspend: float, until: float | None = None) -> np.ndarray:
    """Rows of (on, off): a warehouse stays on until `suspend` seconds pass with nothing running."""
    if not len(start):
        return np.empty((0, 2))
    order = np.argsort(start, kind="stable")
    start, busy_until = start[order], np.maximum.accumulate(end[order])
    if suspend <= 0:
        return np.array([[start[0], max(busy_until[-1], until or 0)]])
    first = np.r_[True, start[1:] > busy_until[:-1] + suspend]
    last = np.r_[first[1:], True]
    on = start[first]
    return np.column_stack([on, np.maximum(busy_until[last] + suspend, on + MINIMUM_SECONDS)])


def billed_seconds(start: np.ndarray, end: np.ndarray, suspend: float, until: float | None = None) -> float:
    s = sessions(start, end, suspend, until)
    return float((s[:, 1] - s[:, 0]).sum())


def thin(start: np.ndarray, end: np.ndarray, every: float, carry: float) -> tuple[np.ndarray, np.ndarray]:
    """Keep one run per `every` seconds, with all of its statements. A kept run also does `carry` (0 to 1) of the work
    of the runs it replaces."""
    order = np.argsort(start, kind="stable")
    start, work = start[order], (end - start)[order]
    kept_start, kept_work, waiting = [], [], 0.0
    began, busy, due = float("-inf"), float("-inf"), False
    for s, w in zip(start.tolist(), work.tolist(), strict=True):
        same = s <= busy + SAME_RUN_SECONDS
        busy = max(busy, s + w)
        if not same:
            # Schedulers jitter, so a run a little early still counts as the next one due.
            due = s >= began + every * 0.95
            began = s if due else began
        if due:
            kept_start.append(max(s, kept_start[-1] + kept_work[-1]) if same else s)
            kept_work.append(w + waiting)
            waiting = 0.0
        else:
            waiting += w * carry
    if kept_work:
        kept_work[-1] += waiting
    s = np.array(kept_start, float)
    return s, s + np.array(kept_work, float)


def connector_cost(rows: float, tiers: list[tuple[float | None, float]]) -> float:
    """Monthly price of one connection. Tiers are (up to million rows, price per million), dearest first."""
    cost, below, millions = 0.0, 0.0, rows / 1e6
    for upto, price in tiers:
        top = millions if upto is None else min(millions, upto)
        cost += max(0.0, top - below) * price
        below = max(below, top)
    return cost
