"""Fit a set of steps into one store day, exactly.

Time is cut into quarter hours from 05:00. A step is placed once, runs without a pause and keeps
its crew size. The choice of start and crew is a mixed integer programme solved by HiGHS, so
"does not fit" means no plan exists, not that a search gave up. Names are added afterwards:
because skills are nested (a lead can do trained work, a trained person can do any work), the
head counts per skill level are enough to guarantee that a named plan exists.
"""

from __future__ import annotations

import random
import time
from collections import defaultdict
from contextvars import ContextVar
from dataclasses import dataclass, field

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, linear_sum_assignment, milp
from scipy.sparse import csr_matrix

SLOTS = 76  # 05:00 to midnight
ANYONE, TRAINED, LEAD = 0, 1, 2
BREAK_LEN = 2
BREAK_FROM, BREAK_UNTIL, BREAK_AFTER_SHIFT = 8, 20, 24
BREAK_WEIGHT = 1000

SOLVE_SECONDS = 4.0
# When a whole search has to stop (time.monotonic), so an odd routine cannot hold the machine.
STOP_AT: ContextVar[float] = ContextVar("STOP_AT", default=float("inf"))


def out_of_time() -> bool:
    return time.monotonic() >= STOP_AT.get()


@dataclass(frozen=True)
class Person:
    name: str
    level: int
    start: int
    end: int


@dataclass(frozen=True)
class Task:
    id: str
    work: int  # person quarter hours
    lo: int
    hi: int
    level: int = ANYONE
    handheld: bool = False
    crew_min: int = 1
    crew_max: int = 1
    weight: int = 5
    after: list[str] = field(default_factory=list)
    needs: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Day:
    people: list[Person]
    tasks: list[Task]
    handhelds: int
    cover: dict[int, int]
    breaks: bool = True


@dataclass(frozen=True)
class Placed:
    id: str
    start: int
    end: int
    crew: int


@dataclass
class Result:
    placed: list[Placed]
    dropped: list[str]
    breaks: list[tuple[str, int, int]]
    missed_breaks: list[str]
    cover_gap: list[int]
    proven: bool
    seats: dict[str, dict[int, list[str]]] = field(default_factory=dict)

    @property
    def fits(self) -> bool:
        return self.proven and not (self.dropped or self.missed_breaks or self.cover_gap)


def _modes(t: Task) -> list[tuple[int, int]]:
    """(crew, length) pairs worth trying: a bigger crew only if it is quicker."""
    out: list[tuple[int, int]] = []
    for crew in range(t.crew_min, t.crew_max + 1):
        length = max(1, -(-t.work // crew))
        if not out or length < out[-1][1]:
            out.append((crew, length))
    return out


def _on_clock(day: Day) -> list[list[int]]:
    return [
        [sum(p.level >= k and p.start <= s < p.end for p in day.people) for s in range(SLOTS)]
        for k in (ANYONE, TRAINED, LEAD)
    ]


def _break_people(day: Day) -> list[Person]:
    return [p for p in day.people if day.breaks and p.end - p.start >= BREAK_AFTER_SHIFT]


def _place(day: Day, on: list[list[int]], need: list[int]):
    """Pick start and crew for every step and break, dropping the lightest steps if it must."""
    # One column per possible (owner, crew, start, end); owner is a step index or a break.
    cols: list[tuple[int, int, int, int]] = []
    owners: list[list[int]] = []
    for i, t in enumerate(day.tasks):
        mine = []
        for crew, length in _modes(t):
            for a in range(max(0, t.lo), min(SLOTS, t.hi) - length + 1):
                mine.append(len(cols))
                cols.append((i, crew, a, a + length))
        owners.append(mine)
    resting = _break_people(day)
    for j, p in enumerate(resting):
        mine = []
        for a in range(p.start + BREAK_FROM, min(p.start + BREAK_UNTIL, p.end - BREAK_LEN) + 1):
            mine.append(len(cols))
            cols.append((len(day.tasks) + j, 1, a, a + BREAK_LEN))
        owners.append(mine)
    weights = [t.weight for t in day.tasks] + [BREAK_WEIGHT] * len(resting)
    if not cols:
        return [None] * len(owners), True

    rows, idx, val, upper = 0, [], [], []

    def add(terms: dict[int, float], limit: float) -> None:
        nonlocal rows
        if sum(v for v in terms.values() if v > 0) <= limit:
            return
        for c, v in terms.items():
            idx.append((rows, c))
            val.append(v)
        upper.append(limit)
        rows += 1

    for mine in owners:
        add(dict.fromkeys(mine, 1.0), 1)

    levels = [t.level for t in day.tasks] + [p.level for p in resting]
    handheld = [t.handheld for t in day.tasks] + [False] * len(resting)
    active: list[list[int]] = [[] for _ in range(SLOTS)]
    for c, (_, _, a, b) in enumerate(cols):
        for s in range(a, b):
            active[s].append(c)
    for s in range(SLOTS):
        for k in (ANYONE, TRAINED, LEAD):
            room = on[k][s] - (need[s] if k == ANYONE else 0)
            add({c: cols[c][1] for c in active[s] if levels[cols[c][0]] >= k}, room)
        add({c: cols[c][1] for c in active[s] if handheld[cols[c][0]]}, day.handhelds)

    index = {t.id: i for i, t in enumerate(day.tasks)}
    for i, t in enumerate(day.tasks):
        for q in t.needs:
            if q not in index:
                continue
            terms = dict.fromkeys(owners[i], 1.0)
            terms.update(dict.fromkeys(owners[index[q]], -1.0))
            add(terms, 0)
        for q in dict.fromkeys([*t.after, *t.needs]):
            if q not in index:
                continue
            # At no moment may this step have started while the earlier one is still to end.
            for s in range(SLOTS):
                late = [c for c in owners[index[q]] if cols[c][3] > s]
                early = [c for c in owners[i] if cols[c][2] <= s]
                if late and early:
                    add(dict.fromkeys(late + early, 1.0), 1)

    cost = np.array([-float(weights[o]) for o, *_ in cols])
    limits = []
    if rows:
        r, c = zip(*idx, strict=True)
        matrix = csr_matrix((val, (r, c)), shape=(rows, len(cols)))
        limits = [LinearConstraint(matrix, -np.inf, np.array(upper))]
    res = milp(
        cost,
        constraints=limits,
        integrality=np.ones(len(cols)),
        bounds=Bounds(0, 1),
        options={
            "time_limit": max(0.05, min(SOLVE_SECONDS, STOP_AT.get() - time.monotonic())),
            "mip_rel_gap": 0,
        },
    )
    if res.x is None:
        return [None] * len(owners), False
    chosen: list[tuple[int, int, int, int] | None] = [None] * len(owners)
    for c in np.flatnonzero(res.x > 0.5):
        chosen[cols[c][0]] = cols[c]
    return chosen, res.status == 0


def _hopeless(day: Day, on: list[list[int]], need: list[int]) -> bool:
    """A step that does not fit even with the whole store to itself."""
    for t in day.tasks:
        for crew, length in _modes(t):
            if t.handheld and crew > day.handhelds:
                continue
            for a in range(max(0, t.lo), min(SLOTS, t.hi) - length + 1):
                if all(
                    crew <= on[k][s] - (need[s] if k == ANYONE else 0)
                    for s in range(a, a + length)
                    for k in range(t.level + 1)
                ):
                    break
            else:
                continue
            break
        else:
            return True
    return False


def _quick_fit(day: Day, on: list[list[int]], need: list[int], tries: int = 30) -> list | None:
    """Try to place everything by hand, in a few shuffled orders. A hit is proof that it fits."""
    if day.handhelds < 1 and any(t.handheld for t in day.tasks):
        return None
    resting = _break_people(day)
    n = len(day.tasks)
    index = {t.id: i for i, t in enumerate(day.tasks)}
    before = [
        {index[q] for q in (*t.after, *t.needs) if q in index} for t in day.tasks
    ] + [set() for _ in resting]
    spans = [
        (max(0, t.lo), min(SLOTS, t.hi), t.level, t.handheld, _modes(t)) for t in day.tasks
    ] + [
        (
            p.start + BREAK_FROM,
            min(p.start + BREAK_UNTIL + BREAK_LEN, p.end),
            p.level,
            False,
            [(1, BREAK_LEN)],
        )
        for p in resting
    ]
    rng = random.Random(7)
    for _ in range(tries):
        room = [[on[k][s] - (need[s] if k == ANYONE else 0) for s in range(SLOTS)] for k in range(3)]
        scans = [day.handhelds] * SLOTS
        chosen: list = [None] * (n + len(resting))
        rank = {i: spans[i][1] + rng.uniform(0, 14) for i in range(len(chosen))}
        todo = set(rank)
        while todo:
            i = min((i for i in todo if not before[i] & todo), key=rank.__getitem__)
            lo, hi, level, handheld, modes = spans[i]
            lo = max([lo, *(chosen[q][3] for q in before[i])])
            best = None
            for crew, length in modes:
                a = s = lo
                while a + length <= hi and s < a + length:
                    if (handheld and scans[s] < crew) or any(
                        room[k][s] < crew for k in range(level + 1)
                    ):
                        a = s + 1
                    s += 1
                if a + length <= hi and (best is None or a + length < best[3]):
                    best = (i, crew, a, a + length)
            if best is None:
                break
            chosen[i] = best
            todo.discard(i)
            for s in range(best[2], best[3]):
                scans[s] -= best[1] if handheld else 0
                for k in range(level + 1):
                    room[k][s] -= best[1]
        if not todo:
            return chosen
    return None


def _pull_forward(day: Day, chosen: list, on: list[list[int]], need: list[int]) -> None:
    """Start each step as early as the rest of the plan allows, so the plan has slack at the end."""
    resting = _break_people(day)
    levels = [t.level for t in day.tasks] + [p.level for p in resting]
    used = [[0] * SLOTS for _ in range(3)]
    scans = [0] * SLOTS

    def book(i: int, col, sign: int) -> None:
        _, crew, a, b = col
        for s in range(a, b):
            for k in range(levels[i] + 1):
                used[k][s] += sign * crew
            if i < len(day.tasks) and day.tasks[i].handheld:
                scans[s] += sign * crew

    for i, col in enumerate(chosen):
        if col:
            book(i, col, 1)
    index = {t.id: i for i, t in enumerate(day.tasks)}
    for _ in range(4):
        moved = False
        order = sorted(
            (i for i in range(len(day.tasks)) if chosen[i]), key=lambda i: chosen[i][2]
        )
        for i in order:
            t, (_, crew, a, b) = day.tasks[i], chosen[i]
            lo = max(0, t.lo)
            for q in (*t.after, *t.needs):
                if q in index and chosen[index[q]]:
                    lo = max(lo, chosen[index[q]][3])
            book(i, chosen[i], -1)
            best = chosen[i]
            for start in range(lo, a):
                span = range(start, start + b - a)
                if all(
                    used[k][s] + crew <= on[k][s] - (need[s] if k == ANYONE else 0)
                    for s in span
                    for k in range(t.level + 1)
                ) and (not t.handheld or all(scans[s] + crew <= day.handhelds for s in span)):
                    best = (i, crew, start, start + b - a)
                    moved = True
                    break
            chosen[i] = best
            book(i, best, 1)
        if not moved:
            return


def _name_seats(day: Day, placed: list[Placed], breaks, need: list[int]):
    """Give every seat a name, quarter hour by quarter hour, changing hands as little as possible."""
    level = {t.id: t.level for t in day.tasks}
    off = {(name, s) for name, a, b in breaks for s in range(a, b)}
    seats: dict[str, dict[int, list[str]]] = defaultdict(dict)
    for s in range(SLOTS):
        here = [p for p in day.people if p.start <= s < p.end and (p.name, s) not in off]
        jobs = [pl for pl in placed if pl.start <= s < pl.end for _ in range(pl.crew)]
        floor = need[s]
        if not jobs:
            continue
        cost = np.zeros((len(jobs) + floor, len(here)))
        for j, p in enumerate(here):
            for i, pl in enumerate(jobs):
                if p.level < level[pl.id]:
                    cost[i, j] = 1e6
                    continue
                stays = p.name in seats[pl.id].get(s - 1, [])
                leaves = any(q >= p.end or (p.name, q) in off for q in range(s, pl.end))
                cost[i, j] = (0 if stays else 20) + (8 if leaves else 0) + p.level - level[pl.id]
            cost[len(jobs) :, j] = p.level
        for i, j in zip(*linear_sum_assignment(cost), strict=True):
            if i < len(jobs):
                seats[jobs[i].id].setdefault(s, []).append(here[j].name)
    return dict(seats)


def fits(day: Day) -> bool:
    """solve(day).fits, without working out what would be dropped when it is plain."""
    if out_of_time():
        return False
    on = _on_clock(day)
    need = [day.cover.get(s, 0) for s in range(SLOTS)]
    if any(n < w for n, w in zip(on[ANYONE], need, strict=True)) or _hopeless(day, on, need):
        return False
    return solve(day, names=False).fits


def solve(day: Day, names: bool = True) -> Result:
    on = _on_clock(day)
    want = [day.cover.get(s, 0) for s in range(SLOTS)]
    need = [min(w, n) for w, n in zip(want, on[ANYONE], strict=True)]
    gap = [s for s in range(SLOTS) if want[s] > need[s]]
    chosen, proven = _quick_fit(day, on, need), True
    if chosen is None:
        chosen, proven = _place(day, on, need)
    n = len(day.tasks)
    if names:
        _pull_forward(day, chosen, on, need)
    placed = [
        Placed(t.id, col[2], col[3], col[1])
        for t, col in zip(day.tasks, chosen[:n], strict=True)
        if col
    ]
    resting = _break_people(day)
    breaks = [(p.name, c[2], c[3]) for p, c in zip(resting, chosen[n:], strict=True) if c]
    result = Result(
        placed=placed,
        dropped=[t.id for t, c in zip(day.tasks, chosen[:n], strict=True) if not c],
        breaks=breaks,
        missed_breaks=[p.name for p, c in zip(resting, chosen[n:], strict=True) if not c],
        cover_gap=gap,
        proven=proven,
    )
    if names:
        result.seats = _name_seats(day, placed, breaks, need)
    return result
