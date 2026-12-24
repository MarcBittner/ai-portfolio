"""Week by week: capacity flows down the priority list, each item takes at most its own people."""
from collections import Counter
from dataclasses import dataclass, field
from fractions import Fraction
from math import lcm

from .plan import Team

LAST_WEEK = 104


def exact(x: float) -> Fraction:
    return Fraction(str(x))


@dataclass(frozen=True)
class Item:
    name: str
    weeks: float
    people: float
    due: int | None
    fixed: bool


@dataclass
class Fit:
    fits: bool
    finish: int | None
    after_item: str | None
    slips: dict[str, int] = field(default_factory=dict)
    blocked_by: list[str] = field(default_factory=list)
    harmless_finish: int | None = None
    finishes: dict[str, int | None] = field(default_factory=dict)


def finish_weeks(items: list[Item], team: Team) -> dict[str, int | None]:
    focus = exact(team.focus)
    weeks = [exact(i.weeks) for i in items]
    people = [exact(i.people) * focus for i in items]
    away = Counter()
    for a in team.away:
        away[a.week] += exact(a.engineers)
    capacities = [max(exact(team.engineers) - away[w], Fraction(0)) * focus for w in range(1, LAST_WEEK + 1)]
    # Whole numbers in one common unit: as exact as fractions, and fast enough to try every place in a long list.
    unit = lcm(*(x.denominator for x in [*weeks, *people, *capacities]))
    left, most = [int(x * unit) for x in weeks], [int(x * unit) for x in people]
    done: dict[str, int | None] = {i.name: None for i in items}
    waiting = list(range(len(items)))
    for week, capacity in enumerate((int(x * unit) for x in capacities), 1):
        for n in waiting:
            if capacity == 0:
                break
            used = min(left[n], capacity, most[n])
            left[n] -= used
            capacity -= used
            if left[n] == 0:
                done[items[n].name] = week
        waiting = [n for n in waiting if left[n]]
        if not waiting:
            break
    return done


def late(finish: int | None, due: int) -> int:
    return max((finish or LAST_WEEK + 1) - due, 0)


def fit(roadmap: list[Item], cut: Item, team: Team, horizon: int) -> Fit:
    """Tries every place in the priority list. Fixed dates may not get later than they already are."""
    before = finish_weeks(roadmap, team)
    options, harmless = [], None
    for place in range(len(roadmap) + 1):
        after = finish_weeks([*roadmap[:place], cut, *roadmap[place:]], team)
        slips = {}
        for i in roadmap:
            slip = late(after[i.name], i.due) - late(before[i.name], i.due)
            if slip > 0:
                slips[i.name] = slip
        broken = [i.name for i in roadmap if i.fixed and i.name in slips]
        finish = after[cut.name]
        in_time = finish is not None and finish <= horizon
        if not broken and finish is not None:
            harmless = min(finish, harmless or finish)
        options.append(Fit(in_time and not broken, finish, roadmap[place - 1].name if place else None,
                           slips, broken if in_time else [], finishes=after))
    good = [o for o in options if o.fits]
    if good:
        return min(good, key=lambda o: (sum(o.slips.values()), o.finish))
    in_time = [o for o in options if o.blocked_by]
    if in_time:
        best = min(reversed(in_time), key=lambda o: sum(o.slips[n] for n in o.blocked_by))
        best.harmless_finish = harmless
        return best
    return options[0]
