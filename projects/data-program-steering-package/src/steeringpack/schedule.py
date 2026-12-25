"""Puts the work on working days: gates first, then people, always in the same order."""
import random
from dataclasses import dataclass, field
from datetime import date, timedelta

from .model import Program

HORIZON = 300
NEVER = HORIZON
TRIES = 120  # with twice as many the sample's dates stay the same


class Unplannable(ValueError):
    pass


def day_number(start: date, day: date) -> int:
    """Working days from start to day. Saturday and Sunday count as the Monday after."""
    def index(d: date) -> int:
        weeks, rest = divmod(d.toordinal() - 1, 7)
        return weeks * 5 + min(rest, 5)

    return index(day) - index(start)


def due_number(start: date, day: date) -> int:
    """The last working day on or before a due date. Due on a Saturday means finished on the Friday."""
    return day_number(start, day + timedelta(days=1)) - 1


def date_of(start: date, number: int) -> date:
    weeks, rest = divmod(start.weekday() + number, 5)
    return start - timedelta(days=start.weekday()) + timedelta(weeks=weeks, days=rest)


@dataclass
class Work:
    name: str
    layer: str
    role: str
    effort: int
    people: int
    after: set[str]
    earliest: int = 0
    held: bool = False


@dataclass
class Schedule:
    start: dict[str, int] = field(default_factory=dict)
    end: dict[str, int] = field(default_factory=dict)  # last working day, -1 for work that was finished before today
    left: dict[str, int] = field(default_factory=dict)


def chain_lengths(work: dict[str, Work]) -> dict[str, float]:
    """Days from the start of each item to the end of the longest chain behind it. Also finds circles."""
    behind: dict[str, list[str]] = {i: [] for i in work}
    for i, w in work.items():
        for a in w.after:
            behind[a].append(i)
    out: dict[str, float] = {}
    open_: set[str] = set()

    def visit(i: str) -> float:
        if i in open_:
            raise Unplannable(f"the work waits for itself in a circle at {i!r}")
        if i not in out:
            open_.add(i)
            out[i] = work[i].effort / work[i].people + max((visit(b) for b in behind[i]), default=0)
            open_.discard(i)
        return out[i]

    for i in work:
        visit(i)
    return out


def upstream(work: dict[str, Work], ids) -> set[str]:
    seen: set[str] = set()
    stack = list(ids)
    while stack:
        i = stack.pop()
        if i in work and i not in seen:
            seen.add(i)
            stack += work[i].after
    return seen


def usual_order(program: Program, work: dict[str, Work], needs: dict[str, set[str]], dice=None) -> list[str]:
    """Work for the earliest milestone first, then the longest chain. With dice, chains get a random stretch."""
    length = chain_lengths(work)
    if dice:
        length = {i: n * dice.uniform(0.4, 1.6) for i, n in length.items()}
    rank = {i: len(needs) for i in work}
    for n, m in enumerate(sorted(needs, key=lambda m: program.milestones[m].due)):
        for i in upstream(work, needs[m]):
            rank[i] = min(rank[i], n)
    return sorted(work, key=lambda i: (rank[i], -length[i], i))


def run(program: Program, work: dict[str, Work], needs: dict[str, set[str]], days: int, order: list[str]) -> Schedule:
    """Each person works one day a day on one item. An item starts when all items before it are finished."""
    out = Schedule(left={i: w.effort for i, w in work.items()})
    left, end = out.left, out.end
    todo = []
    for i in order:
        if work[i].effort == 0 and not work[i].after and not work[i].held:
            out.start[i] = end[i] = -1
        else:
            todo.append(i)
    people = {r: role.people for r, role in program.roles.items()}
    day = 0
    while todo and day < days:
        free = dict(people)
        active = []
        step = days - day
        for i in todo:
            w = work[i]
            if w.held or any(a not in end for a in w.after):
                continue
            if w.earliest > day:
                step = min(step, w.earliest - day)
                continue
            n = min(free[w.role], w.people, left[i])
            if n == 0 and left[i]:
                continue
            free[w.role] -= n
            active.append((i, n))
            step = min(step, left[i] // n if n else 1)
        # Nobody changes place until an item is finished or a new one may start, so these days are taken in one step.
        for i, n in active:
            out.start.setdefault(i, day)
            left[i] -= n * step
        day += step
        for i, _ in active:
            if left[i] == 0:
                end[i] = day - 1
                todo.remove(i)
    return out


def plan(program: Program, work: dict[str, Work], needs: dict[str, set[str]], days: int = HORIZON,
         tries: int = TRIES) -> Schedule:
    """Tries orders of the work: the usual one, some with stretched chains, then the best with one item moved at a time.

    Better means less late at the milestones, then fewer paid days, then earlier milestones.
    """
    due = {m: due_number(program.today, x.due) for m, x in program.milestones.items()}
    dice = random.Random(7)  # Fixed, so the same program gets the same dates at each visit.

    def tried(order: list[str]):
        s = run(program, work, needs, days, order)
        ends = [max((s.end.get(i, NEVER) for i in a), default=-1) for a in needs.values()]
        last: dict[str, int] = {}
        for i, w in work.items():
            last[w.role] = max(last.get(w.role, 0), s.end.get(i, NEVER) + 1)
        total = max(last.values(), default=0)
        cost = sum(r.people * r.cost * (total if r.whole_program else last.get(i, 0)) for i, r in program.roles.items())
        late = sum(max(0, e - due[m]) for m, e in zip(needs, ends, strict=True))
        return (late, cost, sum(ends)), order, s

    starts = [usual_order(program, work, needs)] + [usual_order(program, work, needs, dice) for _ in range(tries // 2)]
    best = min((tried(o) for o in starts), key=lambda t: t[0])
    for _ in range(tries // 2):
        order = list(best[1])
        order.insert(dice.randrange(len(order)), order.pop(dice.randrange(len(order))))
        best = min(tried(order), best, key=lambda t: t[0])
    return best[2]
