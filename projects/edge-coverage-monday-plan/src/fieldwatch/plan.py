"""Who fixes what in which order this week, what gives way for it, and what each customer is left with."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .faults import Fault
from .log import Log

WEEK = 168
HALF_DAYS = 10
MAX_FAULTS = 8
MAX_STEPS = 60_000
SKILLS = ("edge", "cloud", "network")


@dataclass
class Engineer:
    name: str
    place: str  # EU or US
    skills: set[str]
    days: float


@dataclass
class Planned:
    name: str
    owner: str
    days: float
    fixed: bool  # has a date this week that cannot move


@dataclass
class Work:
    fault: str
    first: int  # half day, counted from 0
    days: float
    back: int  # hour of the week when the sites watch again


@dataclass
class Customer:
    cams: int
    watched: float
    lost: float
    broken: bool


@dataclass
class Plan:
    work: dict[str, list[Work]]
    left: dict[str, str]
    stopped: dict[str, float]
    lost: float
    customers: dict[str, Customer] = field(default_factory=dict)
    at_risk: dict[str, float] = field(default_factory=dict)  # work with a date that its owner has no days for
    proven: bool = True  # False when the search stopped before it had ruled out every other plan

    @property
    def broken(self) -> int:
        return sum(c.broken for c in self.customers.values())


def done_hour(half_days: int) -> int:
    """Hours from Monday 08:00 to the end of the n-th half day: noon is 4, five o'clock is 9."""
    day, half = divmod(half_days - 1, 2)
    return day * 24 + (9 if half else 4)


def _halves(days: float) -> int:
    return max(1, round(days * 2))


class Week:
    """Camera hours lost at each site for each hour at which its faults can be fixed."""

    def __init__(self, log: Log, faults: list[Fault], engineers: list[Engineer], planned: list[Planned], target: float) -> None:
        self.log, self.faults, self.engineers, self.planned, self.target = log, faults, engineers, planned, target
        self.names = [f.id for f in faults]
        # Slot n is the end of the n-th half day; slot 0 is a fault that nobody fixes this week.
        self.back = [[WEEK] + [min(WEEK, done_hour(n) + f.wait) for n in range(1, HALF_DAYS + 1)] for f in faults]
        self.customers = sorted({s.customer for s in log.sites.values()})
        # Sites with one fault add up to one row a fault. Sites with several need the worse of them in each hour.
        self.alone: dict[str, dict[int, np.ndarray]] = {c: {} for c in self.customers}
        self.shared: dict[str, list[tuple[int, list[int], list[np.ndarray], dict]]] = {c: [] for c in self.customers}
        on_site: dict[str, list[int]] = {}
        for i, f in enumerate(faults):
            for name in f.sites:
                on_site.setdefault(name, []).append(i)
        hours = np.arange(WEEK)
        for name, mine in on_site.items():
            site = log.sites[name]
            shares = []
            for i in mine:
                hit = faults[i].sites[name]
                began = np.clip(hours + 1 - hit.starts, 0, 1) * hit.lost  # the first hour may be lost in part
                shares.append(np.stack([np.where(hours < self.back[i][n], began, 0) for n in range(HALF_DAYS + 1)]))
            if len(mine) == 1:
                row = self.alone[site.customer].setdefault(mine[0], np.zeros(HALF_DAYS + 1))
                row += shares[0].sum(axis=1) * site.cams
            else:
                self.shared[site.customer].append((site.cams, mine, shares, {}))
        self.past_hours = {c: sum(s.hours * s.cams for s in log.sites.values() if s.customer == c) for c in self.customers}
        self.past_lost = {c: sum(s.hours * s.cams * (1 - s.watched) for s in log.sites.values() if s.customer == c) for c in self.customers}
        self.cams = {c: sum(s.cams for s in log.sites.values() if s.customer == c) for c in self.customers}
        self.kept = {e.name: sum(p.days for p in planned if p.owner == e.name and p.fixed) for e in engineers}
        self.room = {e.name: max(0, int(e.days * 2) - int(np.ceil(self.kept[e.name] * 2))) for e in engineers}
        self.skipped: set[str] = set()

    def lost(self, customer: str, slots: list[int]) -> float:
        """Camera hours the customer loses this week when fault i is fixed at the end of half day slots[i]."""
        total = sum(float(row[slots[i]]) for i, row in self.alone[customer].items())
        for cams, mine, shares, known in self.shared[customer]:
            at = tuple(slots[i] for i in mine)
            if at not in known:
                known[at] = float(np.max([shares[k][n] for k, n in enumerate(at)], axis=0).sum()) * cams
            total += known[at]
        return total

    def watched(self, customer: str, lost: float) -> float:
        """Percent of last week and this one together that the customer's cameras were watched."""
        return 100 * (1 - (self.past_lost[customer] + lost) / (self.past_hours[customer] + self.cams[customer] * WEEK))

    def able(self, fault: Fault) -> list[Engineer]:
        return [e for e in self.engineers if fault.skill in e.skills and (e.place == "EU" or not fault.needs_eu)]

    def why_not(self, fault: Fault) -> str:
        if fault.id in self.skipped:
            return f"only the {MAX_FAULTS} repairs that lose the most hours are planned"
        here = [e for e in self.engineers if e.days > 0]
        if not any(fault.skill in e.skills for e in here):
            return f"nobody who is here this week does {fault.skill} work"
        if not any(e in here for e in self.able(fault)):
            return "someone has to look at EU video, and nobody with the skill is at work in the EU this week"
        return "not enough free days for the people who can do it"

    def schedule(self, order: dict[str, list[int]]) -> Plan:
        slots = [0] * len(self.faults)
        work: dict[str, list[Work]] = {e.name: [] for e in self.engineers}
        for name, todo in order.items():
            at = 0
            for i in todo:
                need = _halves(self.faults[i].days)
                work[name].append(Work(self.names[i], at, self.faults[i].days, self.back[i][at + need]))
                at += need
                slots[i] = at
        done = {i for todo in order.values() for i in todo}
        lost = {c: self.lost(c, slots) for c in self.customers}
        customers = {}
        for c in self.customers:
            percent = self.watched(c, lost[c])
            customers[c] = Customer(self.cams[c], percent, lost[c], percent < self.target)
        here = {e.name for e in self.engineers}
        stopped = {p.name: p.days for p in self.planned if p.owner not in here and not p.fixed}
        at_risk = {p.name: p.days for p in self.planned if p.owner not in here and p.fixed}
        for e in self.engineers:
            short = self.kept[e.name] - e.days
            for p in (p for p in self.planned if p.owner == e.name and p.fixed):
                if short > 0:
                    at_risk[p.name] = min(short, p.days)
                    short -= p.days
            free = e.days - self.kept[e.name] - sum(w.days for w in work[e.name])
            for p in (p for p in self.planned if p.owner == e.name and not p.fixed):
                fits = max(0.0, min(p.days, free))
                free -= fits
                if fits < p.days:
                    stopped[p.name] = p.days - fits
        left = {f.id: self.why_not(f) for i, f in enumerate(self.faults) if i not in done}
        return Plan(work, left, stopped, sum(lost.values()), customers, at_risk)


def evaluate(log: Log, faults: list[Fault], order: dict[str, list[str]], engineers: list[Engineer], planned: list[Planned], target: float) -> Plan:
    week = Week(log, faults, engineers, planned, target)
    return week.schedule({n: [week.names.index(i) for i in ids] for n, ids in order.items()})


def ticket_order(log: Log, faults: list[Fault], engineers: list[Engineer], planned: list[Planned], target: float) -> Plan:
    """What a team does without a plan: the oldest ticket goes to whoever is free first."""
    week = Week(log, faults, engineers, planned, target)
    order: dict[str, list[int]] = {e.name: [] for e in engineers}
    used = {e.name: 0 for e in engineers}
    for i in sorted(range(len(faults)), key=lambda i: (faults[i].since, faults[i].id)):
        need = _halves(faults[i].days)
        free = [e.name for e in week.able(faults[i]) if used[e.name] + need <= week.room[e.name]]
        if free:
            who = min(free, key=lambda n: used[n])
            order[who].append(i)
            used[who] += need
    return week.schedule(order)


def compare(log: Log, faults: list[Fault], plan: Plan, other: Plan) -> list[dict]:
    """Camera hours saved at each fault against the other plan, largest first.

    The other plan is turned into this one a repair at a time, so the parts add up when a site has two faults.
    """
    week = Week(log, faults, [], [], 0)

    def slots(p: Plan) -> list[int]:
        done = {w.fault: w.first + _halves(w.days) for work in p.work.values() for w in work}
        return [done.get(f.id, 0) for f in faults]

    mine, at = slots(plan), slots(other)
    lost = sum(week.lost(c, at) for c in week.customers)
    out = []
    for i, f in enumerate(faults):
        a, b = week.back[i][mine[i]], week.back[i][at[i]]
        at[i] = mine[i]
        now = sum(week.lost(c, at) for c in week.customers)
        if a != b:
            out.append({"fault": f.id, "back": a, "instead": b, "saved": lost - now})
        lost = now
    return sorted(out, key=lambda r: -r["saved"])


def best_plan(log: Log, faults: list[Fault], engineers: list[Engineer], planned: list[Planned], target: float, first: str = "promises",
              max_steps: int = MAX_STEPS) -> Plan:
    """The plan that breaks the fewest promises, or loses the fewest hours.

    Repairs are placed one by one, most urgent first. A half-made plan is dropped as soon as it could not win even if
    each repair still to be placed got the earliest gap that is free now: later is never better, so that is a true bound.
    """
    week = Week(log, faults, engineers, planned, target)
    urgent = sorted(range(len(faults)), key=lambda i: -sum(log.sites[s].cams * h.lost * max(0, WEEK - h.starts) for s, h in faults[i].sites.items()))
    week.skipped = {week.names[i] for i in urgent[MAX_FAULTS:]}
    urgent = urgent[:MAX_FAULTS]
    need = [_halves(f.days) for f in faults]
    who = {i: [e.name for e in week.able(faults[i])] for i in urgent}
    # Two people with the same skills, place and room are the same for the search until one of them has work.
    alike = {e.name: (frozenset(e.skills), e.place, week.room[e.name]) for e in engineers}
    busy = {e.name: [False] * week.room[e.name] for e in engineers}
    slots = [0] * len(faults)
    placed: dict[int, tuple[str, int]] = {}
    touched = [c for c in week.customers if any(i in week.alone[c] or any(i in mine for _, mine, _, _ in week.shared[c]) for i in urgent)]
    best: tuple = (float("inf"),)
    best_placed: dict[int, tuple[str, int]] = {}
    steps = 0

    def gaps(i: int) -> list[tuple[int, str]]:
        """Where fault i can still go: (first half day, engineer), earliest first."""
        out, seen = [], set()
        for n in who[i]:
            like = (alike[n], tuple(busy[n]))
            if like not in seen:
                seen.add(like)
                out += [(at, n) for at in range(len(busy[n]) - need[i] + 1) if not any(busy[n][at:at + need[i]])]
        return sorted(out, key=lambda g: g[0])

    def bound(k: int) -> tuple:
        at = slots.copy()
        for i in urgent[k:]:
            free = gaps(i)
            at[i] = free[0][0] + need[i] if free else 0
        lost = [week.lost(c, at) for c in touched]
        broken = sum(week.watched(c, x) < target for c, x in zip(touched, lost, strict=True))
        total = round(sum(lost), 6)
        work = sum(need[i] for i in placed)
        return (broken, total, work) if first == "promises" else (total, broken, work)

    def place(k: int) -> None:
        nonlocal best, best_placed, steps
        steps += 1
        if (best_placed and steps > max_steps) or bound(k) >= best:
            return
        if k == len(urgent):
            best, best_placed = bound(k), placed.copy()
            return
        i = urgent[k]
        for at, n in gaps(i):
            busy[n][at:at + need[i]] = [True] * need[i]
            placed[i], slots[i] = (n, at), at + need[i]
            place(k + 1)
            busy[n][at:at + need[i]] = [False] * need[i]
            del placed[i]
            slots[i] = 0
        place(k + 1)

    place(0)
    order: dict[str, list[int]] = {e.name: [] for e in engineers}
    for i, (n, _) in sorted(best_placed.items(), key=lambda x: x[1][1]):
        order[n].append(i)
    plan = week.schedule(order)
    plan.proven = steps <= max_steps
    return plan
