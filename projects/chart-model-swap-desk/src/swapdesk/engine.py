"""Compares two models by reading only the charts on which they disagree.

A chart on which both give the same answer adds the same to both error counts, so it cannot
change the difference between them. The difference is bounded with Tango's score interval for
paired proportions, and harm counts as shown only on an exact sign test. Reading stops when
every way the unread charts could still turn out gives the same verdict, so looking after each
chart does not weaken the test.
"""

from dataclasses import dataclass
from functools import lru_cache
from math import comb, sqrt

from .models import Case, Question

Z = {90: 1.2815515655, 95: 1.6448536270, 99: 2.3263478740}
ALPHA = {Z[90]: 0.10, Z[95]: 0.05, Z[99]: 0.01}
MAX_STATES = 60_000


def score(b: float, c: float, n: float, d: float) -> float:
    aa, bb, cc = 2 * n, -b - c + (2 * n - b + c) * d, -c * d * (1 - d)
    q = (sqrt(max(0.0, bb * bb - 4 * aa * cc)) - bb) / (2 * aa)
    spread = n * (2 * q + d * (1 - d))
    gap = b - c - n * d
    if spread <= 0:
        return 0.0 if gap == 0 else gap * float("inf")
    return gap / sqrt(spread)


@lru_cache(maxsize=20_000)
def upper(b: float, c: float, n: float, z: float) -> float:
    low, high = (b - c) / n, 1.0
    for _ in range(60):
        mid = (low + high) / 2
        if score(b, c, n, mid) > -z:
            low = mid
        else:
            high = mid
    return high


def bounds(b: float, c: float, n: float, z: float) -> tuple[float, float]:
    """One-sided bounds on the extra share of charts the candidate harms: b only it misses, c only the current model misses."""
    return -upper(c, b, n, z), upper(b, c, n, z)


def chance(b: int, c: int) -> float:
    """How often b or more of b + c misses would fall on the candidate if both models were equally careful."""
    return sum(comb(b + c, k) for k in range(b, b + c + 1)) / 2 ** (b + c)


@lru_cache(maxsize=50_000)
def verdict(b: int, c: int, n: int, limit: float, z: float) -> str:
    if (b - c) / n < limit and score(b, c, n, limit) <= -z:
        return "switch"
    return "keep" if b > c and chance(b, c) <= ALPHA[z] else "open"


@dataclass
class Judgement:
    harm_new: int
    harm_old: int
    fuss_new: int
    fuss_old: int
    unread: int
    unclear: int
    verdict: str | None
    low: float
    high: float


def side(q: Question, c: Case) -> str:
    """Which model gives the harmful answer here."""
    return "new" if c.candidate == q.harmful else "old"


def loose(q: Question) -> dict[str, int]:
    out = {"new": 0, "old": 0}
    for c in q.cases:
        if c.answer in (None, "unclear"):
            out[side(q, c)] += 1
    return out


def ends(b: int, c: int, more_new: int, more_old: int, n: int, limit: float, z: float) -> set[str]:
    return {verdict(b + i, c + j, n, limit, z) for i in range(more_new + 1) for j in range(more_old + 1)}


def judge(q: Question, limit: float, z: float) -> Judgement:
    harm, fuss = {"new": 0, "old": 0}, {"new": 0, "old": 0}
    for c in q.cases:
        if c.answer in (None, "unclear"):
            continue
        s = side(q, c)
        if c.answer != q.harmful:
            harm[s] += 1
        else:
            fuss["old" if s == "new" else "new"] += 1
    left = loose(q)
    possible = ends(harm["new"], harm["old"], left["new"], left["old"], q.charts, limit, z)
    low, _ = bounds(harm["new"], harm["old"] + left["old"], q.charts, z)
    _, high = bounds(harm["new"] + left["new"], harm["old"], q.charts, z)
    return Judgement(
        harm["new"], harm["old"], fuss["new"], fuss["old"], sum(1 for c in q.cases if c.answer is None),
        sum(1 for c in q.cases if c.answer == "unclear"), possible.pop() if len(possible) == 1 else None, low, high,
    )


def next_case(q: Question, limit: float, z: float) -> str | None:
    """The unread chart that leaves the fewest charts to read on average, given how the read ones turned out."""
    first = {}
    for c in q.cases:
        if c.answer is None:
            first.setdefault(side(q, c), c.id)
    if len(first) < 2:
        return next(iter(first.values()), None)
    j, left = judge(q, limit, z), loose(q)
    kind = better_kind(j.harm_new, j.fuss_old, left["new"], j.harm_old, j.fuss_new, left["old"], q.charts, limit, z)
    return first[kind]


def better_kind(b: int, b_not: int, more_new: int, c: int, c_not: int, more_old: int, n: int, limit: float, z: float) -> str:
    if (more_new + 1) * (more_new + 2) * (more_old + 1) * (more_old + 2) / 4 > MAX_STATES:
        return "new" if more_new >= more_old else "old"
    # Backward over the charts still unread: x and y are unread, i and j how many of the read ones were harmful misses.
    # A miss is as likely as the share seen so far, starting from one in two.
    wait: dict[tuple[int, int, int, int], tuple[float, frozenset[str]]] = {}
    kind = "new"
    for x in range(more_new + 1):
        for y in range(more_old + 1):
            for i in range(more_new - x + 1):
                for k in range(more_old - y + 1):
                    if not x and not y:
                        wait[x, y, i, k] = 0.0, frozenset((verdict(b + i, c + k, n, limit, z),))
                        continue
                    options, open_ = [], frozenset()
                    if x:
                        p = (b + i + 1) / (b + b_not + more_new - x + 2)
                        hit, miss = wait[x - 1, y, i + 1, k], wait[x - 1, y, i, k]
                        options.append((1 + p * hit[0] + (1 - p) * miss[0], "new"))
                        open_ = hit[1] | miss[1]
                    if y:
                        p = (c + k + 1) / (c + c_not + more_old - y + 2)
                        hit, miss = wait[x, y - 1, i, k + 1], wait[x, y - 1, i, k]
                        options.append((1 + p * hit[0] + (1 - p) * miss[0], "old"))
                        open_ = hit[1] | miss[1]
                    best = min(options)
                    kind = best[1]
                    wait[x, y, i, k] = (0.0 if len(open_) == 1 else best[0]), open_
    return kind


def charts_needed(b: int, c: int, n: int, limit: float, z: float) -> int | None:
    """Charts needed to clear the limit if the rates stay as they are now."""
    if (b - c) / n >= limit:
        return None
    low, high = 1.0, 1.0
    while upper(b * high, c * high, n * high, z) > limit:
        low, high = high, high * 2
        if high > 4096:
            return None
    for _ in range(40):
        mid = (low + high) / 2
        if upper(b * mid, c * mid, n * mid, z) > limit:
            low = mid
        else:
            high = mid
    return int(n * high) + 1
