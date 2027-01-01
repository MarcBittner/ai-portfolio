"""The sums of a draw. Ranges are exact: sampling without replacement from a closed set."""

from dataclasses import dataclass
from functools import cache
from math import comb

MARKED_SAMPLE, REJECTED_SAMPLE = 100, 150


@dataclass(frozen=True)
class Part:
    size: int
    read: int
    hits: int

    @property
    def estimate(self):
        return self.size * self.hits / self.read if self.read else 0.0


@dataclass(frozen=True)
class Figures:
    found: float
    found_low: float
    found_high: float
    wrong: float
    wrong_low: float
    wrong_high: float
    left: float
    left_low: int
    left_high: int
    unread: int
    unread_left: int


def _tail(size, good, read, lo, hi):
    return sum(comb(good, i) * comb(size - good, read - i) for i in range(lo, hi + 1))


def _first(lo, hi, test):
    """Smallest x in [lo, hi] for which the monotone test is true."""
    while lo < hi:
        mid = (lo + hi) // 2
        if test(mid):
            hi = mid
        else:
            lo = mid + 1
    return lo


@cache
def bounds(size, read, hits, one_in):
    """Every number of hits in the whole part that gives neither tail a chance of 1/one_in or less."""
    if read >= size:
        return hits, hits
    total = comb(size, read)
    lowest, highest = hits, size - read + hits
    low = _first(lowest, highest,
                 lambda good: _tail(size, good, read, hits, min(read, good)) * one_in > total)
    high = _first(low, highest + 1,
                  lambda good: good > highest
                  or _tail(size, good, read, 0, hits) * one_in <= total) - 1
    return low, high


def _range(part, one_in):
    if not part.size:
        return 0, 0
    return bounds(part.size, part.read, part.hits, one_in)


def _share(a, b):
    return a / (a + b) if a + b else 0.0


def figures(parts):
    marked, rejected, error = parts["marked"], parts["rejected"], parts["error"]
    found = marked.estimate
    missed = rejected.estimate + error.estimate
    # Two parts are uncertain at once, so each gets half of the allowed error (1/40 a side).
    f_low, f_high = _range(marked, 80)
    m_low, m_high = (sum(x) for x in zip(_range(rejected, 80), _range(error, 80), strict=True))
    w_low, w_high = _range(marked, 40)
    l_low, l_high = (sum(x) for x in zip(_range(rejected, 40), _range(error, 40), strict=True))
    hits = rejected.hits + error.hits
    unread = rejected.size - rejected.read + error.size - error.read
    return Figures(
        found=_share(found, missed),
        found_low=_share(f_low, m_high),
        found_high=_share(f_high, m_low),
        wrong=(marked.read - marked.hits) / marked.read if marked.read else 0.0,
        wrong_low=1 - w_high / marked.size if marked.size else 0.0,
        wrong_high=1 - w_low / marked.size if marked.size else 0.0,
        left=missed,
        left_low=l_low,
        left_high=l_high,
        unread=unread,
        unread_left=l_high - hits,
    )


def sample_size(name, size):
    limit = {"marked": MARKED_SAMPLE, "rejected": REJECTED_SAMPLE}.get(name, size)
    return min(limit, size)


def coverage(truth, draws, rng):
    """truth: part -> (size, good). How often the range for the share found holds the true share."""
    good_marked = truth["marked"][1]
    real = _share(good_marked, truth["rejected"][1] + truth["error"][1])
    held = 0
    for _ in range(draws):
        parts = {}
        for name, (size, good) in truth.items():
            read = sample_size(name, size)
            parts[name] = Part(size, read, sum(x < good for x in rng.sample(range(size), read)))
        f = figures(parts)
        held += f.found_low <= real <= f.found_high
    return held
