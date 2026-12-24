"""AI-assisted against hand-written changes, like for like.

AI-assisted work is rarely a fair sample: it goes to small or safe changes first. So failure rates are compared inside
cells of the same risk and size, and the cell gaps are averaged with Mantel-Haenszel weights.
"""
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date
from math import sqrt
from statistics import median

from .intake import Change

FAILURE_WINDOW_DAYS = 14
Z90 = 1.645
SIZES = ("small", "medium", "large")


def size_of(lines: int) -> str:
    return "small" if lines <= 100 else "medium" if lines <= 400 else "large"


@dataclass
class Comparison:
    raw_ai: float | None = None
    raw_hand: float | None = None
    raw_gap: float | None = None
    gap: float | None = None
    low: float | None = None
    high: float | None = None
    ai_matched: int = 0
    hand_matched: int = 0
    ai_unmatched: int = 0
    too_young: int = 0
    cycle_ai: float | None = None
    cycle_hand: float | None = None
    cells: list[dict] = field(default_factory=list)


def _points(share: float) -> float:
    return round(share * 100, 1) + 0.0


def compare(rows: list[Change], as_of: date) -> Comparison:
    c = Comparison()
    old = [r for r in rows if (as_of - r.merged).days >= FAILURE_WINDOW_DAYS]
    c.too_young = len(rows) - len(old)
    tally: dict[tuple[str, str], dict[bool, list[int]]] = defaultdict(lambda: {True: [0, 0], False: [0, 0]})
    for r in old:
        cell = tally[(r.risk, size_of(r.lines))][r.ai]
        cell[0] += 1
        cell[1] += r.failed

    total = {ai: [sum(t[ai][i] for t in tally.values()) for i in (0, 1)] for ai in (True, False)}
    if total[True][0]:
        c.raw_ai = _points(total[True][1] / total[True][0])
    if total[False][0]:
        c.raw_hand = _points(total[False][1] / total[False][0])
    if c.raw_ai is not None and c.raw_hand is not None:
        c.raw_gap = round(c.raw_ai - c.raw_hand, 1) + 0.0

    both = {k: t for k, t in tally.items() if t[True][0] and t[False][0]}
    weights = {k: t[True][0] * t[False][0] / (t[True][0] + t[False][0]) for k, t in both.items()}
    whole = sum(weights.values())
    gap = variance = 0.0
    for risk in ("low", "high"):
        for size in SIZES:
            t = tally.get((risk, size))
            if not t:
                continue
            (n1, x1), (n0, x0) = t[True], t[False]
            share = weights.get((risk, size), 0) / whole if whole else 0
            c.cells.append({"risk": risk, "size": size, "ai": n1, "ai_failed": x1, "hand": n0, "hand_failed": x0,
                            "gap": _points(x1 / n1 - x0 / n0) if n1 and n0 else None, "weight": round(share * 100)})
            if not share:
                c.ai_unmatched += n1
                continue
            c.ai_matched += n1
            c.hand_matched += n0
            gap += share * (x1 / n1 - x0 / n0)
            # One added pass and one added failure per side: a cell without failures must not count as certain.
            for n, x in ((n1, x1), (n0, x0)):
                p = (x + 1) / (n + 2)
                variance += share**2 * p * (1 - p) / (n + 2)
    if whole:
        half = Z90 * sqrt(variance)
        c.gap, c.low, c.high = _points(gap), _points(gap - half), _points(gap + half)
    for ai, name in ((True, "cycle_ai"), (False, "cycle_hand")):
        hours = [r.cycle_hours for r in rows if r.ai == ai and r.cycle_hours is not None]
        if hours:
            setattr(c, name, round(median(hours), 1))
    return c
