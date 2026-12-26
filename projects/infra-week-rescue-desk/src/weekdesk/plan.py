"""Who does what, when. An exact search (integer programming), so "cannot be saved" is a result and not a guess."""
from dataclasses import dataclass, field

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import csr_array

from .model import WORKDAYS, Place, Week, desk_hours, on_time, order, serves, window_block

# With at most 40 jobs a week, one date of a higher kind always outweighs all dates of the lower kinds together.
WEIGHT = {"directive": 1681, "audit": 41, "own": 1, "none": 0}
SECONDS = 2.0


class SearchFailed(Exception):
    pass


@dataclass
class Plan:
    places: dict[str, Place]
    missed: list[str]
    cost: int
    proven: bool
    moved: list[str] = field(default_factory=list)


def options(week: Week) -> list[tuple[int, int, str]]:
    """Every (job, person, block) that no single rule forbids."""
    out = []
    for i, j in enumerate(week.jobs):
        for k, p in enumerate(week.people):
            if j.skill not in p.can:
                continue
            if j.where == "desk":
                blocks = [d for d in WORKDAYS if j.hours <= desk_hours(week, p, d) + 1e-9]
            else:
                blocks = [window_block(w.day) for w in week.windows
                          if serves(w, j) and j.hours <= w.hours + 1e-9 and w.day not in p.away and p.windows > 0]
            out += [(i, k, b) for b in blocks if order(b) >= order(j.not_before)]
    return out


def _rows(week: Week, opts: list[tuple[int, int, str]]) -> tuple[list[dict[int, float]], list[float], int]:
    """Constraints as sparse rows with an upper limit. Columns: the options, then one per person and window."""
    n = len(opts)
    index = {j.id: i for i, j in enumerate(week.jobs)}
    by_job = [[] for _ in week.jobs]
    by_spot: dict[tuple[int, str], list[int]] = {}
    for c, (i, k, b) in enumerate(opts):
        by_job[i].append(c)
        by_spot.setdefault((k, b), []).append(c)
    rows, limit = [], []

    def add(row, top):
        rows.append(row)
        limit.append(top)

    for cols in by_job:
        add(dict.fromkeys(cols, 1.0), 1)
    length = {window_block(w.day): w.hours for w in week.windows}
    works = {}
    for (k, b), cols in by_spot.items():
        cap = length[b] if b in length else desk_hours(week, week.people[k], b)
        add({c: week.jobs[opts[c][0]].hours for c in cols}, cap)
        if b in length:
            y = works[k, b] = n + len(works)
            for c in cols:
                add({c: 1.0, y: -1.0}, 0)
    for k, p in enumerate(week.people):
        mine = [y for (kk, _), y in works.items() if kk == k]
        if len(mine) > p.windows:
            add(dict.fromkeys(mine, 1.0), p.windows)
    for i, j in enumerate(week.jobs):
        for first in j.after:
            for b in {opts[c][2] for c in by_job[i]}:
                row = {c: 1.0 for c in by_job[i] if opts[c][2] == b}
                row |= {c: -1.0 for c in by_job[index[first]] if order(opts[c][2]) < order(b)}
                add(row, 0)
        for other in j.apart:
            for b in {opts[c][2] for c in by_job[i]}:
                add({c: 1.0 for c in by_job[i] + by_job[index[other]] if opts[c][2] == b}, 1)
    return rows, limit, n + len(works)


def _search(cost, rows, limit, width):
    data = [(r, c, v) for r, row in enumerate(rows) for c, v in row.items()]
    r, c, v = zip(*data, strict=True)
    a = csr_array((v, (r, c)), shape=(len(rows), width))
    got = milp(cost, constraints=LinearConstraint(a, -np.inf, limit), integrality=np.ones(width), bounds=Bounds(0, 1),
               options={"mip_rel_gap": 0, "time_limit": SECONDS})
    return got


def solve(week: Week, base: dict[str, Place] | None = None, dates_only: bool = False,
          keep: frozenset[str] = frozenset()) -> Plan:
    """First the fewest missed dates by importance. Then, with those dates fixed, as much other work and as few moves as possible.
    Between dates that weigh the same, those in `keep` win. The first search is the same with and without `dates_only`, so a step
    that was tried saves the same dates once it is taken."""
    base = base or {}
    opts = options(week)
    if not opts:
        return _plan(week, {}, True, base)
    rows, limit, width = _rows(week, opts)
    save = np.zeros(width)
    for c, (i, k, b) in enumerate(opts):
        j = week.jobs[i]
        if j.due != "later" and on_time(j, Place(person=week.people[k].name, block=b)):
            save[c] = -WEIGHT[j.kind] - (0.01 if j.id in keep else 0)
    first = _search(save, rows, limit, width)
    if first.x is None:
        raise SearchFailed
    x, proven = first.x, first.status == 0
    if not dates_only:
        soft = np.zeros(width)
        soft[len(opts):] = 1  # each evening or weekend window somebody gives up
        for c, (i, k, b) in enumerate(opts):
            j = week.jobs[i]
            here = Place(person=week.people[k].name, block=b)
            soft[c] = -(400 if j.due != "later" else 60) + 0.05 * order(b) + (8 if j.id in base and base[j.id] != here else 0)
        in_time: dict[int, list[int]] = {}
        for c, (i, _, _) in enumerate(opts):
            if save[c]:
                in_time.setdefault(i, []).append(c)
        kept = [dict.fromkeys(cols, -1.0) for cols in in_time.values() if any(x[c] > 0.5 for c in cols)]
        second = _search(soft, rows + kept, limit + [-1.0] * len(kept), width)
        if second.x is not None:
            x = second.x
            proven = proven and second.status == 0
    places = {week.jobs[opts[c][0]].id: Place(person=week.people[opts[c][1]].name, block=opts[c][2]) for c in range(len(opts)) if x[c] > 0.5}
    return _plan(week, places, proven, base)


def _plan(week, places, proven, base) -> Plan:
    late = [j for j in week.jobs if not on_time(j, places.get(j.id))]
    late.sort(key=lambda j: (-WEIGHT[j.kind], j.id))
    return Plan(places, [j.id for j in late], sum(WEIGHT[j.kind] for j in late), proven,
                [j.id for j in week.jobs if j.id in base and places.get(j.id) != base[j.id]])
