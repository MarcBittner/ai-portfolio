"""Week by week: capacity flows down the priority list, each item takes at most its own people."""
from dataclasses import dataclass, field
from fractions import Fraction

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
    left = [exact(i.weeks) for i in items]
    done: dict[str, int | None] = {i.name: None for i in items}
    focus = exact(team.focus)
    for week in range(1, LAST_WEEK + 1):
        away = sum((exact(a.engineers) for a in team.away if a.week == week), Fraction(0))
        capacity = max(exact(team.engineers) - away, Fraction(0)) * focus
        for n, item in enumerate(items):
            if left[n] > 0:
                used = min(left[n], capacity, exact(item.people) * focus)
                left[n] -= used
                capacity -= used
                if left[n] == 0:
                    done[item.name] = week
        if not any(left):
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
