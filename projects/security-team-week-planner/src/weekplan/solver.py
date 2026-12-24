"""Choose one option for every piece of work so that nobody is booked twice.

One person can finish a set of jobs in time exactly when, for every pair (release, due), the jobs that live
inside that window need no more than the hours the person has in it. That makes the timetable a set of linear
rows, so an integer program finds the best plan and can prove there is none better.
"""

import time
from collections import defaultdict
from dataclasses import dataclass, field

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import coo_array


@dataclass(frozen=True)
class Option:
    give: str
    person: str | None
    effort: int  # tenths of a day
    release: int
    due: int
    cost: float = 0
    breach: int = 0
    vendor: int = 0
    weeks: int = 0
    tie: int = 0


@dataclass
class Slot:
    item: str
    options: list[Option]


@dataclass
class Solution:
    chosen: list[Option]
    breach: int
    cost: float
    proven: bool = True
    days: dict = field(default_factory=dict)


class TooHard(Exception):
    pass


def solve(slots: list[Slot], caps: dict[str, list[int]], budget: int, seconds: float = 6) -> Solution:
    if not slots:
        return Solution([], 0, 0)
    flat = [(n, o) for n, s in enumerate(slots) for o in s.options]
    rows, cols, vals, low, high = [], [], [], [], []

    def row(entries, lo, hi):
        for col, val in entries:
            rows.append(len(low))
            cols.append(col)
            vals.append(val)
        low.append(lo)
        high.append(hi)

    for n in range(len(slots)):
        row([(c, 1) for c, (m, _) in enumerate(flat) if m == n], 1, 1)
    if any(o.vendor for _, o in flat):
        row([(c, o.vendor) for c, (_, o) in enumerate(flat) if o.vendor], 0, budget)
    by_person = defaultdict(list)
    for c, (_, o) in enumerate(flat):
        if o.person is not None:
            by_person[o.person].append((c, o))
    for person, mine in by_person.items():
        for release in {o.release for _, o in mine}:
            for due in {o.due for _, o in mine}:
                inside = [(c, o.effort) for c, o in mine if o.release >= release and o.due <= due]
                if inside:
                    row(inside, 0, sum(caps[person][release:due + 1]))

    size = len(flat)
    base = LinearConstraint(coo_array((vals, (rows, cols)), shape=(len(low), size)).tocsr(), low, high)
    limits, proven, x = [base], True, None
    deadline = time.monotonic() + seconds
    for aim in ("breach", "cost", "tie"):
        c = np.array([getattr(o, aim) for _, o in flat], dtype=float)
        if not c.any():
            continue
        left = max(0.2, deadline - time.monotonic())
        r = milp(c, constraints=limits, integrality=np.ones(size), bounds=Bounds(0, 1),
                 options={"mip_rel_gap": 0, "time_limit": left})
        if r.x is None:
            if x is None:
                raise TooHard
            proven = proven and aim == "tie"
            break
        # Which of two equally good plans is shown is taste, so only the first two aims have to be proven.
        proven = proven and (r.status == 0 or aim == "tie")
        x = np.round(r.x)
        limits.append(LinearConstraint(c, -np.inf, float(c @ x) + 1e-6))
    if x is None:
        r = milp(np.zeros(size), constraints=limits, integrality=np.ones(size), bounds=Bounds(0, 1))
        if r.x is None:
            raise TooHard
        x = np.round(r.x)
    chosen = [flat[c][1] for c in np.flatnonzero(x)]
    return Solution(chosen, sum(o.breach for o in chosen), sum(o.cost for o in chosen), proven)


def lay_out(chosen, caps: dict[str, list[int]], people, rank=None) -> dict | None:
    """Work day by day, nearest date first, `rank` between equal dates. Returns {position: {day: tenths}}, or None if a date is missed.

    It shares nothing with the integer program, so it doubles as the check on it.
    """
    done: dict[int, dict[int, int]] = {n: {} for n in range(len(chosen))}
    for person in people:
        left = {n: o.effort for n, o in enumerate(chosen) if o.person == person}
        for day, cap in enumerate(caps[person]):
            for n in sorted(left, key=lambda n: (chosen[n].due, rank[n] if rank else 0, n)):
                if chosen[n].release > day or not cap:
                    continue
                part = min(cap, left[n])
                done[n][day] = part
                cap -= part
                left[n] -= part
                if not left[n]:
                    del left[n]
            if any(chosen[n].due <= day for n in left):
                return None
        if left:
            return None
    return done
