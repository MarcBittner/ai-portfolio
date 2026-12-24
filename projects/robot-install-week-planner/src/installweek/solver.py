"""Finds the cheapest way to staff ten working days, exactly.

Time runs in half days. For each person every feasible run of jobs is worked out first (subset dynamic programming
that keeps all non-dominated runs). Then the jobs are split over the people the same way.
"""

import math
from dataclasses import dataclass
from operator import itemgetter

from .geo import road_miles
from .model import HELD_DAY, HORIZON_DAYS, SKILL_NAMES, Territory

END = HORIZON_DAYS * 2
COMMUTE_MILES, DRIVE_MILES = 60, 300
HOURS_PER_HALF = 4
MAX_JOBS_EACH = 5


@dataclass(frozen=True)
class Fit:
    halves: int
    coach_hours: int
    coached: tuple[str, ...]
    handover: bool


@dataclass
class Booking:
    job: str
    person: str
    travel_start: int
    start: int
    end: int
    travel_end: int  # end of the trip home when this is the last job, else equal to end
    days_late: int
    cost: float
    coach_hours: int
    coached: tuple[str, ...]


@dataclass
class Plan:
    cost: float
    manager_hours: int
    bookings: dict[str, Booking]
    held: list[str]


def _front(rows: list[tuple], keys: int) -> list[tuple]:
    """Drop every row that another row equals or beats on its first `keys` values."""
    if len(rows) == 1:
        return rows
    kept: list[tuple] = []
    if keys == 2:  # sorted by the first value, a row survives only if its second is the lowest so far
        for r in sorted(rows, key=itemgetter(0, 1)):
            if not kept or r[1] < kept[-1][1]:
                kept.append(r)
        return kept
    for r in sorted(rows, key=lambda x: x[:keys]):
        if not any(all(k[i] <= r[i] for i in range(keys)) for k in kept):
            kept.append(r)
    return kept


def _apart(runs: dict[int, list[tuple]], mask: int, jobs: int):
    """The runs that share no job with `mask`. Walks the runs or the sets of free jobs, whichever are fewer."""
    free = (1 << jobs) - 1 & ~mask
    if len(runs) <= 1 << free.bit_count():
        yield from ((sub, options) for sub, options in runs.items() if not mask & sub)
        return
    sub = free
    while True:
        if sub in runs:
            yield sub, runs[sub]
        if not sub:
            return
        sub = (sub - 1) & free


class Planner:
    def __init__(self, t: Territory):
        self.t = t
        self.manager = next((p for p in t.people if p.manager), None)
        self._legs: dict[tuple[str, str], int] = {}
        self.ready = [self._ready(j) for j in t.jobs]
        self.fits = [[self._fit(p, j) for j in t.jobs] for p in t.people]
        self.open = [[h for h in range(END) if h // 2 + 1 not in p.off] for p in t.people]
        self.free_days = [2 if p.recent_hours > 60 else 1 if p.recent_hours > 50 else 0 for p in t.people]
        self._runs = [self._chains(i) for i in range(len(t.people))]

    # facts about one job or one pair

    def miles(self, a: str, b: str) -> float:
        return road_miles(a, b)

    def leg(self, a: str, b: str) -> int:
        if (a, b) not in self._legs:
            m = road_miles(a, b)
            self._legs[a, b] = self._legs[b, a] = 0 if m <= COMMUTE_MILES else 1 if m <= DRIVE_MILES else 2
        return self._legs[a, b]

    @staticmethod
    def _ready(job) -> int | None:
        """First half day the site can take somebody; None when a failing check has no date."""
        day = job.ready_from
        for c in job.checks:
            if not c.ok:
                if c.fixed_by is None:
                    return None
                day = max(day, c.fixed_by + 1)
        return (day - 1) * 2

    def _gaps(self, p, j):
        for task in j.tasks:
            yield task, task.level - p.skills.get(task.skill, 0)

    def _can_coach(self, p, task) -> bool:
        m = self.manager
        return bool(m and m is not p and task.skill != "safety" and m.skills.get(task.skill, 0) >= task.level)

    def _fit(self, p, j) -> Fit | None:
        halves = coach = 0
        coached = []
        for task, gap in self._gaps(p, j):
            h = math.ceil(task.days * 2)
            if gap > 0:
                if gap > 1 or not self._can_coach(p, task):
                    return None
                h = math.ceil(h * 1.5)
                coach += h
                coached.append(task.skill)
            halves += h
        handover = j.started and j.booked != p.name
        return Fit(halves + handover, coach, tuple(dict.fromkeys(coached)), handover)

    def fit(self, person: int, job: int) -> Fit | None:
        return self.fits[person][job]

    def hold_cost(self, job: int) -> float:
        j = self.t.jobs[job]
        return (HELD_DAY - j.due) * j.late_cost

    def nights(self, person: int, job: int) -> int:
        far = self.leg(self.t.people[person].home, self.t.jobs[job].city) > 0
        return math.ceil(self.fits[person][job].halves / 2) if far else 0

    def skill_block(self, person: int, job: int) -> str:
        p, j = self.t.people[person], self.t.jobs[job]
        for task, gap in self._gaps(p, j):
            if gap <= 0 or (gap == 1 and self._can_coach(p, task)):
                continue
            head = f"{SKILL_NAMES[task.skill]} level {p.skills.get(task.skill, 0)}, needs {task.level}"
            head = head[0].upper() + head[1:]
            if task.skill == "safety":
                return head + ": a sign-off cannot be coached"
            if gap > 1 or p.manager:
                return head
            return head + ", and nobody can coach it"
        return ""

    def why_not(self, person: int, job: int) -> str:
        """Why this person cannot take this job even with nothing else to do; empty when they can."""
        p = self.t.people[person]
        block = self.skill_block(person, job)
        if block:
            return block
        if self.ready[job] is None:
            return "Site not ready, and no date for the fix"
        cap = self.t.policy.max_nights
        if self.nights(person, job) > cap:
            return f"{self.nights(person, job)} nights away, limit is {cap}"
        if (1 << job) not in self._runs[person]:
            free = self.free_days[person]
            return "Does not fit in the ten days" + (f" with {free} day{'s' * (free > 1)} free after "
                                                     f"{p.recent_hours:g} h weeks" if free else "")
        hours = min(r[0] for r in self._runs[person][1 << job])
        if hours > self.t.policy.manager_hours:
            whose = "" if p.manager else " of coaching"
            return f"Takes {hours} of your hours{whose}, you have {self.t.policy.manager_hours}"
        return ""

    # one person's run of jobs

    def _move(self, person: int, at: int, halves: int) -> int | None:
        """The moment `halves` open half days have passed since `at`."""
        if halves == 0:
            return at
        left = [h for h in self.open[person] if h >= at]
        return left[halves - 1] + 1 if len(left) >= halves else None

    def _step(self, person: int, state: tuple, place: str, job: int):
        """state = (time, busy half days, cost); returns the new state and the booking's moments."""
        fit, ready, j = self.fits[person][job], self.ready[job], self.t.jobs[job]
        if fit is None or ready is None:
            return None
        time, busy, cost = state
        leg = self.leg(place, j.city)
        first = next((h for h in self.open[person] if h >= time), None)
        arrive = self._move(person, time, leg)
        if first is None or arrive is None:
            return None
        start = next((h for h in self.open[person] if h >= max(arrive, ready)), None)
        end = None if start is None else self._move(person, start, fit.halves)
        if end is None:
            return None
        late = max(0, math.ceil(end / 2) - j.due)
        policy = self.t.policy
        step = late * j.late_cost + (policy.trip_cost if leg else 0)
        step += policy.change_cost if j.booked and j.booked != self.t.people[person].name else 0
        # Somebody who has to wait for the site travels as late as possible.
        depart = first
        while leg and (later := next((h for h in self.open[person] if h > depart), None)) is not None:
            if (at := self._move(person, later, leg)) is None or at > start:
                break
            depart = later
        return (end, busy + leg + fit.halves, cost + step), (depart if leg else start, start, end, late, step)

    def _finish(self, person: int, state: tuple, last_city: str):
        time, busy, cost = state
        leg = self.leg(last_city, self.t.people[person].home)
        home = self._move(person, time, leg)
        if home is None or busy + leg + 2 * self.free_days[person] > len(self.open[person]):
            return None
        return home, busy + leg, cost + (self.t.policy.trip_cost if leg else 0)

    def _origin(self, person: int) -> str:
        p = self.t.people[person]
        return next((j.city for j in self.t.jobs if j.id == p.at), p.home)

    def _hours(self, person: int, busy: int, jobs) -> int:
        if self.t.people[person].manager:
            return busy * HOURS_PER_HALF
        return sum(self.fits[person][j].coach_hours for j in jobs)

    def _chains(self, person: int) -> dict[int, list[tuple]]:
        """For every set of jobs one person can do: rows (manager hours, cost, order), none beaten by another."""
        jobs = self.t.jobs
        cap = self.t.policy.max_nights
        layer = {(0, -1): [(0, 0, 0, ())]}
        done: dict[int, list[tuple]] = {0: [(0, 0, ())]}
        for _ in range(MAX_JOBS_EACH):
            grown: dict[tuple[int, int], list[tuple]] = {}
            for (mask, last), rows in layer.items():
                place = self._origin(person) if last < 0 else jobs[last].city
                for j in range(len(jobs)):
                    if mask >> j & 1 or self.fits[person][j] is None:
                        continue
                    if sum(self.nights(person, i) for i in (*rows[0][3], j)) > cap:
                        continue
                    for time, busy, cost, order in rows:
                        step = self._step(person, (time, busy, cost), place, j)
                        if step:
                            grown.setdefault((mask | 1 << j, j), []).append((*step[0], (*order, j)))
            layer = {k: _front(v, 3) for k, v in grown.items()}
            for (mask, last), rows in layer.items():
                for time, busy, cost, order in rows:
                    end = self._finish(person, (time, busy, cost), jobs[last].city)
                    if end:
                        hours = self._hours(person, end[1], order)
                        total = end[2] + hours * self.t.policy.manager_hour_cost
                        done.setdefault(mask, []).append((hours, total, order))
        return {m: _front(r, 2) for m, r in done.items()}

    def replay(self, person: int, order) -> dict | None:
        """One given order of jobs for one person, with every rule applied."""
        if not order:
            return {"cost": 0, "hours": 0, "busy": 0, "steps": [], "home": 0}
        if len(order) > MAX_JOBS_EACH or any(self.fits[person][j] is None for j in order):
            return None
        if sum(self.nights(person, j) for j in order) > self.t.policy.max_nights:
            return None
        state, place, steps = (0, 0, 0), self._origin(person), []
        for j in order:
            step = self._step(person, state, place, j)
            if step is None:
                return None
            state, place = step[0], self.t.jobs[j].city
            steps.append((j, *step[1]))
        end = self._finish(person, state, place)
        if end is None:
            return None
        hours = self._hours(person, end[1], order)
        return {"cost": end[2] + hours * self.t.policy.manager_hour_cost, "hours": hours, "busy": end[1], "steps": steps, "home": end[0]}

    # the whole team

    def allowed(self, only: dict[int, set[int]] | None = None) -> list[set[int]]:
        """For each job who may take it; -1 stands for holding it. Pins of the reader are part of the input."""
        everyone = set(range(len(self.t.people)))
        names = {p.name: i for i, p in enumerate(self.t.people)}
        out = []
        for i, j in enumerate(self.t.jobs):
            who = everyone | {-1}
            if j.pin:
                who = {-1} if j.pin == "hold" else {names[j.pin]}
            if only and i in only:
                who = only[i]
            out.append(who)
        return out

    def solve(self, only: dict[int, set[int]] | None = None) -> Plan | None:
        may = self.allowed(only)
        jobs, budget = self.t.jobs, self.t.policy.manager_hours
        table: dict[int, list[tuple]] = {0: [(0, 0, ())]}
        for person in range(len(self.t.people)):
            runs = {m: r for m, r in self._runs[person].items()
                    if all(person in may[j] for j in range(len(jobs)) if m >> j & 1)}
            grown: dict[int, list[tuple]] = {}
            for mask, rows in table.items():
                for sub, options in _apart(runs, mask, len(jobs)):
                    into = grown.setdefault(mask | sub, [])
                    for h, c, picks in rows:
                        for h2, c2, order in options:
                            if h + h2 <= budget:
                                into.append((h + h2, c + c2, (*picks, order)))
            table = {m: _front(r, 2) for m, r in grown.items() if r}
        best = None
        for mask, rows in table.items():
            left = [j for j in range(len(jobs)) if not mask >> j & 1]
            if any(-1 not in may[j] for j in left):
                continue
            extra = sum(self.hold_cost(j) for j in left)
            for h, c, picks in rows:
                key = (c + extra, h, len(left), picks)
                if best is None or key < best:
                    best = key
        return self._plan(best[3]) if best else None

    def _plan(self, picks) -> Plan:
        bookings: dict[str, Booking] = {}
        cost = hours = 0
        for person, order in enumerate(picks):
            run = self.replay(person, order)
            cost += run["cost"]
            hours += run["hours"]
            for n, (j, depart, start, end, late, step) in enumerate(run["steps"]):
                job, fit = self.t.jobs[j], self.fits[person][j]
                bookings[job.id] = Booking(job.id, self.t.people[person].name, depart, start, end,
                                           run["home"] if n == len(run["steps"]) - 1 else end, late, step,
                                           fit.coach_hours, fit.coached)
        held = [j.id for j in self.t.jobs if j.id not in bookings]
        cost += sum(self.hold_cost(i) for i, j in enumerate(self.t.jobs) if j.id in held)
        return Plan(cost, hours, bookings, held)
