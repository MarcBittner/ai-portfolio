"""Who does what by when, and which date gives way.

The rules are ranked: a lower rule never costs a higher one anything. Each rank is solved to its best value
as a mixed-integer program, then held there while the next rank is solved. timetable() checks the result.
"""
import time
from dataclasses import dataclass, replace
from datetime import date
from itertools import pairwise
from typing import Literal

import numpy as np
from pydantic import BaseModel, Field
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import coo_array

from . import apart
from .days import DAYS, EPS, WEEKS, timetable
from .errors import InputError
from .tables import FIXED, SET_BY, Book, Item, Person

RANKS = ("incident", "law", "contract", "us", "days late", "moved", "spend", "own", "lost hours")
TIME_LIMIT = 12.0
NEVER = 2 * DAYS  # working days late that count for work nobody can do in these four weeks


class Choices(BaseModel):
    dates: dict[str, Literal["keep", "agreed", "ask", "stop"]] = Field(default={}, max_length=200)
    people: dict[str, str] = Field(default={}, max_length=200)
    funding: dict[str, Literal["yes", "no"]] = Field(default={}, max_length=100)
    budget: float = Field(default=0, ge=0, le=1_000_000)
    extra_hours: float = Field(default=0, ge=0, le=20)


@dataclass
class Row:
    id: str
    status: str  # on time, agreed, moved, late, nobody, stopped
    person: str = ""
    by: date | None = None
    finish: date | None = None
    handover: float = 0.0
    needs_access: bool = False


@dataclass
class Plan:
    rows: list[Row]
    weeks: dict[str, list[float]]
    room: dict[str, list[float]]
    daily: dict[tuple[str, int], float]
    score: list[float]
    spend: float
    extra: float
    proven: bool


@dataclass(frozen=True)
class Way:
    """One way to do one item: this person, finished by this date."""
    item: Item
    person: Person
    status: str
    by: date


def settle(book: Book, choices: Choices) -> list[tuple[Item, bool]]:
    """The items still in play after the director's answers, and whether each date may move."""
    out = []
    for item in book.work:
        answer = choices.dates.get(item.id)
        if answer == "stop":
            continue
        if answer in ("agreed", "ask") and (item.set_by in FIXED or item.move_to is None):
            raise InputError(f"{item.id}: this date cannot move, so there is nothing to agree.")
        if answer == "agreed":
            out.append((replace(item, due=item.move_to, move_to=None), False))
        else:
            out.append((item, answer == "ask" or (answer != "keep" and item.can_move(book))))
    return out


def able(book: Book, item: Item, choices: Choices) -> list[Person]:
    college = book.colleges[item.college]
    if choices.funding.get(item.college) == "no" and item.needs not in college.covers \
            and item.set_by not in FIXED:
        return []
    pinned = choices.people.get(item.id)
    people = [p for p in book.people if item.needs in p.skills and p.name not in item.not_by]
    if pinned:
        people = [p for p in people if p.name == pinned]
        if not people:
            raise InputError(f"{item.id}: {pinned} cannot take this. It needs '{item.needs}' "
                             "and must not be someone it rules out.")
    return [p for p in people if not p.outside or choices.budget > 0]


class _Model:
    def __init__(self, book: Book, choices: Choices, must: str | None):
        self.book, self.choices, self.must = book, choices, must
        self.items = settle(book, choices)
        cal = book.calendar
        self.ways: list[Way] = []
        for item, may_move in self.items:
            for p in able(book, item, choices):
                self.ways.append(Way(item, p, "on time", item.due))
                if item.id == must:
                    continue
                if may_move:
                    self.ways.append(Way(item, p, "moved", item.move_to))
                for week in range(1, WEEKS + 1):
                    if week * 5 > cal.end(item.due):
                        self.ways.append(Way(item, p, "late", cal.day(week * 5 - 1)))
        # Hours are planned in stretches between the dates that matter, which is as exact as planning days.
        cuts = {0, DAYS, *range(0, DAYS, 5)}
        cuts |= {cal.end(w.by) for w in self.ways}
        cuts |= {min(book.start_for(w.item, w.person), DAYS) for w in self.ways}
        edges = sorted(cuts)
        self.stretches = list(pairwise(edges))
        self.pairs = list({(w.item.id, w.person.name): (w.item, w.person) for w in self.ways}.values())
        self.n_ways, self.n_items = len(self.ways), len(self.items)
        self.first_hour = self.n_ways + self.n_items
        self.first_extra = self.first_hour + len(self.pairs) * len(self.stretches)
        self.staff = [p for p in book.people if not p.outside]
        self.size = self.first_extra + len(self.staff) * WEEKS
        self.cells, self.low, self.high = [], [], []
        self._rules(must)

    def _add(self, terms, low, high):
        self.cells += [(len(self.low), col, value) for col, value in terms]
        self.low.append(low)
        self.high.append(high)

    def _rules(self, must):
        book, cal = self.book, self.book.calendar
        self.upper = np.full(self.size, np.inf)
        self.upper[:self.first_hour] = 1
        self.upper[self.first_extra:] = self.choices.extra_hours
        for n, (item, _) in enumerate(self.items):
            picks = [(k, 1) for k, w in enumerate(self.ways) if w.item is item]
            self._add([*picks, (self.n_ways + n, 1)], 1, 1)
            if item.id == must:
                self.upper[self.n_ways + n] = 0
        by_pair = {}
        for k, w in enumerate(self.ways):
            by_pair.setdefault((w.item.id, w.person.name), []).append((k, w))
        load = {}
        for n, (item, person) in enumerate(self.pairs):
            need, start = book.hours_for(item, person), book.start_for(item, person)
            ways = by_pair[item.id, person.name]
            cols = [self.first_hour + n * len(self.stretches) + s for s in range(len(self.stretches))]
            for s, (a, _) in enumerate(self.stretches):
                if a < start:
                    self.upper[cols[s]] = 0
                load.setdefault((person.name, s), []).append((cols[s], 1))
            self._add([*((c, 1) for c in cols), *((k, -need) for k, _ in ways)], 0, 0)
            for limit in sorted({cal.end(w.by) for _, w in ways} - {DAYS}):
                after = [(c, 1) for c, (a, _) in zip(cols, self.stretches, strict=True) if a >= limit]
                self._add([*after, *((k, -need) for k, w in ways if cal.end(w.by) > limit)], -np.inf, 0)
        for person in book.people:
            for s, (a, b) in enumerate(self.stretches):
                share, week = (b - a) / 5, a // 5
                extra = [] if person.outside else [
                    (self.first_extra + self.staff.index(person) * WEEKS + week, -share)]
                self._add([*load.get((person.name, s), []), *extra], -np.inf, person.week_hours[week] * share)
        self._add([(k, w.person.rate * book.hours_for(w.item, w.person)) for k, w in enumerate(self.ways)],
                  -np.inf, self.choices.budget)
        for name, answer in self.choices.funding.items():
            if answer == "no" and name in book.colleges:
                # Incident and legal work goes ahead unpaid, so only the rest has to fit in the hours bought.
                fixed = sum(i.hours for i, _ in self.items if i.college == name and i.set_by in FIXED)
                self._add([(k, w.item.hours) for k, w in enumerate(self.ways)
                           if w.item.college == name and w.item.set_by not in (*FIXED, "us")],
                          -np.inf, max(0.0, book.colleges[name].hours_left - fixed))

    def cost(self, rank: str) -> np.ndarray:
        book, c = self.book, np.zeros(self.size)
        for n, (item, _) in enumerate(self.items):
            if rank == item.set_by:
                c[self.n_ways + n] = item.risk
            elif rank == ("own" if item.set_by == "us" else "days late"):
                c[self.n_ways + n] = item.risk * NEVER
        if rank == "lost hours":
            c[self.first_extra:] = 1
        for k, w in enumerate(self.ways):
            if w.status == "late" and rank == w.item.set_by:
                c[k] = w.item.risk
            elif w.status != "on time" and rank == (
                    "own" if w.item.set_by == "us" else {"late": "days late", "moved": "moved"}[w.status]):
                c[k] = w.item.risk * book.calendar.between(w.item.due, w.by)
            elif rank == "spend":
                c[k] = w.person.rate * book.hours_for(w.item, w.person)
            elif rank == "lost hours":
                c[k] = book.handover(w.item, w.person)
        return c

    def first_try(self) -> np.ndarray:
        """A plain plan to start from: most pressing work first, each to whoever loses the fewest hours."""
        book, cal = self.book, self.book.calendar
        jobs = {p.name: [] for p in book.people}
        picked, bought = {}, {}
        for item, _ in self.items:
            if item.set_by in FIXED:
                bought[item.college] = bought.get(item.college, 0) + item.hours
        order = sorted(self.items, key=lambda x: (SET_BY.index(x[0].set_by), -x[0].risk, x[0].due))
        for item, _ in order:
            capped = self.choices.funding.get(item.college) == "no" and item.set_by == "contract"
            if capped and bought.get(item.college, 0) + item.hours > book.colleges[item.college].hours_left:
                continue
            ways = [(k, w) for k, w in enumerate(self.ways) if w.item is item and not w.person.outside]
            for k, w in sorted(ways, key=lambda x: (x[1].by, book.handover(item, x[1].person))):
                job = (item.id, book.hours_for(item, w.person), book.start_for(item, w.person), w.by)
                if timetable(cal, w.person.week_hours, [*jobs[w.person.name], job]).fits:
                    jobs[w.person.name].append(job)
                    picked[item.id] = k
                    if capped:
                        bought[item.college] = bought.get(item.college, 0) + item.hours
                    break
        x = np.zeros(self.size)
        for n, (item, _) in enumerate(self.items):
            x[picked.get(item.id, self.n_ways + n)] = 1
        tables = {p.name: timetable(cal, p.week_hours, jobs[p.name]).hours for p in book.people}
        for n, (item, person) in enumerate(self.pairs):
            for s, (a, b) in enumerate(self.stretches):
                x[self.first_hour + n * len(self.stretches) + s] = sum(
                    tables[person.name].get((item.id, d), 0.0) for d in range(a, b))
        return x

    def _best(self, c, whole, rules, seconds):
        def work():
            r = milp(c, integrality=whole, bounds=Bounds(0, self.upper), constraints=rules,
                     options={"time_limit": seconds, "mip_rel_gap": 1e-9})
            return r.status, r.x

        return apart.run(work, seconds) or (None, None)

    def solve(self, ranks, hold, stop):
        rows, cols, values = zip(*self.cells, strict=True)
        matrix = coo_array((values, (rows, cols)), shape=(len(self.low), self.size)).tocsr()
        rules = [LinearConstraint(matrix, self.low, self.high)]
        rules += [LinearConstraint(self.cost(rank), -np.inf, value + 1e-3) for rank, value in hold.items()]
        whole = np.zeros(self.size)
        whole[:self.first_hour] = 1
        x, score, proven = None if self.must or hold else self.first_try(), [], True
        for rank in ranks:
            c = self.cost(rank)
            if x is None or c @ x > 1e-6:
                left = stop - time.monotonic()
                status, y = self._best(c, whole, rules, max(left if x is None else left / 2, 0.2))
                found = y is not None and bool(np.isfinite(y).all())
                proven = proven and found and status == 0
                if found and (x is None or c @ y < c @ x):
                    x = y
                elif x is None:
                    if status == 2:
                        return None, [], True
                    raise InputError("These tables are too large to work this out in the time allowed. Send fewer rows.")
            value = float(c @ x)
            score.append(abs(round(value, 4)))
            if value < 1e-6:
                self.upper[c > 0] = 0  # The best is nothing at all, so what would cost something is off the table.
            else:
                rules.append(LinearConstraint(c, -np.inf, value + 1e-6))
        return x, score, proven


def choose(book: Book, choices: Choices, must: str | None = None, ranks=RANKS,
           hold: dict[str, float] | None = None, stop: float | None = None) -> Plan | None:
    """The best plan. With `must`, that item has to be on time. `hold` caps what each rank may cost.
    `stop` is the time.monotonic() at which the solver has to give up.

    None means that this cannot be done.
    """
    model = _Model(book, choices, must)
    if not model.ways:
        if must:
            return None
        x, score, proven = np.zeros(model.size), [0.0] * len(ranks), True
    else:
        x, score, proven = model.solve(ranks, hold or {}, stop or time.monotonic() + TIME_LIMIT)
        if x is None:
            return None
    cal = book.calendar
    picked = {w.item.id: w for k, w in enumerate(model.ways) if x[k] > 0.5}
    room = {p.name: list(p.week_hours) for p in book.people}
    for n, p in enumerate(model.staff):
        for week in range(WEEKS):
            room[p.name][week] += max(0.0, float(x[model.first_extra + n * WEEKS + week]))

    finish, daily = {}, {}
    weeks = {p.name: [0.0] * WEEKS for p in book.people}
    for p in book.people:
        mine = sorted((w for w in picked.values() if w.person is p),
                      key=lambda w: (w.status == "late", -w.item.risk, w.item.due))
        jobs = {w.item.id: (w.item.id, book.hours_for(w.item, p), book.start_for(w.item, p), w.by) for w in mine}
        # A late item is still wanted soon: pull its date forward as far as the other dates allow.
        for w in (w for w in mine if w.status == "late"):
            for day in range(cal.end(w.item.due) + 1, DAYS):
                sooner = {**jobs, w.item.id: (*jobs[w.item.id][:3], cal.day(day - 1))}
                if timetable(cal, room[p.name], list(sooner.values())).fits:
                    jobs = sooner
                    break
        table = timetable(cal, room[p.name], list(jobs.values()))
        proven = proven and table.fits
        finish.update(table.finish)
        for (id, day), h in table.hours.items():
            daily[id, day] = h
            weeks[p.name][day // 5] += h

    rows = []
    for item in book.work:
        w = picked.get(item.id)
        if choices.dates.get(item.id) == "stop":
            rows.append(Row(item.id, "stopped"))
        elif w is None:
            rows.append(Row(item.id, "nobody"))
        else:
            agreed = w.status == "on time" and choices.dates.get(item.id) == "agreed"
            done = cal.day(finish[item.id]) if item.id in finish else None
            rows.append(Row(item.id, "agreed" if agreed else w.status, w.person.name,
                            done if w.status == "late" else w.by, done, book.handover(item, w.person),
                            not book.knows(item, w.person)))
    spend = sum(w.person.rate * book.hours_for(w.item, w.person) for w in picked.values())
    extra = sum(sum(room[p.name]) - sum(p.week_hours) for p in model.staff)
    return Plan(rows, weeks, room, daily, score, round(spend, 2), extra if extra > EPS else 0.0, proven)
