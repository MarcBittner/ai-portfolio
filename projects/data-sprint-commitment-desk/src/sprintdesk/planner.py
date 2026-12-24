"""Decides what a ten-day sprint can hold when broken pipelines take part of it.

The sprint is played day by day. Repairs come out of each person's day first, a finished fix gives those hours back
from the next day on, and a promise counts only if it is finished by its date.
"""
import itertools
from dataclasses import dataclass, field, replace
from datetime import date, timedelta

DAYS = 10
MUST = 1e9  # cost of breaking a "must do", above any real amount
STEPS = 60_000  # sprints and branches tried before the search settles for the best plan so far
EPS = 1e-9


@dataclass
class Person:
    name: str
    hours: float  # build hours in a normal day, after meetings and reviews
    skills: set[str]
    off: set[date] = field(default_factory=set)
    lead: bool = False


@dataclass
class Repair:
    """One root cause: repair hours per sprint by person, and the cost of its late deliveries per sprint."""
    cause: str
    hours: dict[str, float]
    late_cost: float = 0


@dataclass
class Item:
    id: str
    kind: str  # promise or fix
    skill: str
    hours: float
    cost: float = 0
    due: date | None = None
    cause: str | None = None
    removes: float = 0
    needs: tuple[str, ...] = ()
    pin: str = "auto"  # auto, in, out
    owner: str | None = None


@dataclass
class Plan:
    order: dict[str, list[str]]
    finish: dict[str, int]
    cost: float
    unmet: list[str]
    complete: bool

    @property
    def owner(self) -> dict[str, str]:
        return {i: who for who, items in self.order.items() for i in items}


def sprint_days(start: date) -> list[date]:
    return [start + timedelta(days=7 * w + d) for w in range(2) for d in range(5)]


@dataclass
class Problem:
    start: date
    people: list[Person]
    items: list[Item]
    repairs: list[Repair]
    ahead: float  # sprints after this one that a fix is credited for
    hour_cost: float

    def __post_init__(self):
        self.days = sprint_days(self.start)
        self.by_id = {i.id: i for i in self.items}
        self.build = {p.name: [0.0 if d in p.off else p.hours for d in self.days] for p in self.people}
        self.load = {r.cause: self._spread(r) for r in self.repairs}
        self.fixes = {i.id: i for i in self.items if i.kind == "fix"}
        self.due = {i.id: self._due(i) for i in self.items}
        fixable = {f.cause for f in self.fixes.values()}
        self.fixed_load = self._total(c for c in self.load if c not in fixable)
        self.fixable = [r for r in self.repairs if r.cause in fixable]
        self._repair_days: dict[tuple[float, ...], dict[str, list[float]]] = {}
        self.base_cost = sum(self._repair_cost(r, []) for r in self.repairs if r.cause not in fixable)

    def _due(self, i: Item) -> int:
        """Index of the last day that still meets the date."""
        return DAYS - 1 if i.due is None else sum(d <= i.due for d in self.days) - 1

    def matters(self, i: Item) -> bool:
        return i.due is None or i.due <= self.days[-1] + timedelta(days=2)

    def _spread(self, r: Repair) -> dict[str, list[float]]:
        """Repairs fall on whoever has done them before. If that person is away, the others at work share them."""
        load = {p.name: [0.0] * DAYS for p in self.people}
        for k, day in enumerate(self.days):
            here = [p for p in self.people if day not in p.off]
            for who, hours in r.hours.items():
                known = [p for p in here if p.name == who]
                for p in known or [p for p in here if not p.lead] or here:
                    load[p.name][k] += hours / DAYS / len(known or [q for q in here if not q.lead] or here)
        return load

    def _total(self, causes) -> dict[str, list[float]]:
        out = {p.name: [0.0] * DAYS for p in self.people}
        for c in causes:
            for who, days in self.load[c].items():
                for k, h in enumerate(days):
                    out[who][k] += h
        return out

    def repair_days(self, shares: tuple[float, ...]) -> dict[str, list[float]]:
        """Repair hours by person and day when this share of each fixable cause is left."""
        if shares not in self._repair_days:
            total = {who: list(days) for who, days in self.fixed_load.items()}
            for r, share in zip(self.fixable, shares, strict=True):
                for who, days in self.load[r.cause].items():
                    total[who] = [a + b * share for a, b in zip(total[who], days, strict=True)]
            self._repair_days[shares] = total
        return self._repair_days[shares]

    def _repair_cost(self, r: Repair, done: list[tuple[int, float]]) -> float:
        now, left, last = 0.0, 1.0, 0
        for day, removes in sorted(done):
            now += left * (day + 1 - last) / DAYS
            left, last = left * (1 - removes), day + 1
        now += left * (DAYS - last) / DAYS
        later = r.late_cost + sum(r.hours.values()) * self.hour_cost
        return now * r.late_cost + left * self.ahead * later

    def miss_cost(self, i: Item) -> float:
        cost = i.cost if i.kind == "promise" and self.matters(i) else 0.0
        return cost + (MUST if i.pin == "in" else 0.0)

    def cost(self, finish: dict[str, int]) -> float:
        total = self.base_cost + sum(self.miss_cost(i) for i in self.items if i.id not in finish)
        for r in self.fixable:
            done = [(finish[f.id], f.removes) for f in self.fixes.values() if f.cause == r.cause and f.id in finish]
            total += self._repair_cost(r, done)
        return total

    def share_left(self, finish: dict[str, int], cause: str) -> float:
        left = 1.0
        for f in self.fixes.values():
            if f.cause == cause and f.id in finish:
                left *= 1 - f.removes
        return left


def simulate(p: Problem, order: dict[str, list[str]], bad: float = 1.0, trace: dict | None = None) -> dict[str, int]:
    """Day each item is finished, for the items that make their date. `bad` multiplies the repair hours."""
    items = p.by_id
    left = {i: items[i].hours for ids in order.values() for i in ids}
    todo = {who: list(order.get(who, ())) for who in p.build}
    ended: dict[str, int] = {}
    shares = dict.fromkeys((r.cause for r in p.fixable), 1.0)
    for day in range(DAYS):
        repairs = p.repair_days(tuple(shares.values()))
        today = []
        for who, queue in todo.items():
            if not queue and trace is None:
                continue
            build, repair = p.build[who][day], repairs[who][day] * bad
            free, k = build - repair, 0
            if trace is not None:
                trace[who, day] = {"build": build, "repair": repair, "work": {}}
            while free > EPS and k < len(queue):
                i = queue[k]
                if items[i].needs and any(n not in ended for n in items[i].needs):
                    k += 1
                    continue
                spent = min(free, left[i])
                left[i] -= spent
                free -= spent
                if trace is not None and spent > EPS:
                    trace[who, day]["work"][i] = spent
                if left[i] <= EPS:
                    today.append(queue.pop(k))
        for i in today:
            ended[i] = day
            if i in p.fixes and p.fixes[i].cause in shares:
                shares[p.fixes[i].cause] *= 1 - p.fixes[i].removes
    return {i: d for i, d in ended.items() if d <= p.due[i]}


def _orders(p: Problem, items: list[str]) -> list[list[str]]:
    """Promises run by date. Fixes go as early as they can, so try them behind none, one, two... of the promises."""
    promises = sorted((i for i in items if i not in p.fixes),
                      key=lambda i: (p.due[i], -p.miss_cost(p.by_id[i]), i))
    fixes = [i for i in items if i in p.fixes]
    if not fixes:
        return [promises]
    dated = sum(p.due[i] < DAYS - 1 for i in promises)
    return [promises[:cut] + list(f) + promises[cut:]
            for f in itertools.permutations(fixes) for cut in range(dated + 1)]


class _Search:
    def __init__(self, p: Problem, limit: int = STEPS):
        self.p = p
        self.steps, self.limit = 0, limit
        self.best = (p.cost({}), 0, 0)
        self.order: dict[str, list[str]] = {q.name: [] for q in p.people}
        self.finish: dict[str, int] = {}
        # Fixes first: once they are settled, another promise can only slow the others down, so a clash is final.
        self.items = sorted((i for i in p.items if i.pin != "out"),
                            key=lambda i: (i.kind != "fix", -p.miss_cost(i) / i.hours, i.id))
        self.n_fixes = sum(i.kind == "fix" for i in self.items)
        self.room = {q.name: sum(max(0.0, h - r) for h, r in zip(p.build[q.name], p.fixed_load[q.name], strict=True))
                     for q in p.people}
        self.first = {(w, i.id): self.soonest(w, i) for i in self.items[:self.n_fixes] for w in self.owners(i)}
        self.sets = self._keepable()

    def owners(self, i: Item) -> list[str]:
        return [q.name for q in self.p.people if i.skill in q.skills and i.owner in (None, q.name)]

    def soonest(self, who: str, f: Item) -> int:
        """First day this person could finish the fix with nothing else to do and only this cause still breaking."""
        left = f.hours
        load = self.p.load.get(f.cause, {}).get(who, [0.0] * DAYS)
        for day in range(DAYS):
            left -= max(0.0, self.p.build[who][day] - self.p.fixed_load[who][day] - load[day])
            if left <= EPS:
                return day
        return DAYS

    def _keepable(self) -> list[list[tuple[float, list[float]]]]:
        """For each depth, every set of open promises: what the others cost, and the hours each group of owners owes."""
        promises = self.items[self.n_fixes:]
        teams = {i.id: frozenset(self.owners(i)) for i in promises}
        kinds = [t for t in dict.fromkeys(teams.values()) if t]
        self.groups = list(dict.fromkeys(frozenset().union(*c) for n in range(1, len(kinds) + 1)
                                         for c in itertools.combinations(kinds, n)))[:20]
        out = []
        for k in range(len(promises) + 1):
            sets = [(0.0, [0.0] * len(self.groups))]
            for i in promises[k:]:
                miss = self.p.miss_cost(i)
                owed = [i.hours if teams[i.id] <= g else 0.0 for g in self.groups]
                kept = [(m, [a + b for a, b in zip(h, owed, strict=True)]) for m, h in sets] if teams[i.id] else []
                sets = kept + [(m + miss, h) for m, h in sets]
            out.append(sorted(sets, key=lambda x: x[0]))
        return out

    def floor(self, chosen: dict[str, list[str]], room: dict[str, float], skipped: float, k: int) -> float:
        """The least this branch can cost: fixes land on their first possible day, and the open promises only have to
        fit the hours of the people able to do them, split any way."""
        first = {i: self.first[who, i] for who, items in chosen.items() for i in items if i in self.p.fixes}
        for i in self.items[k:self.n_fixes]:
            first[i.id] = min([self.first[w, i.id] for w in self.owners(i)], default=DAYS)
        repairs = sum(self.p._repair_cost(r, [(first[f.id], f.removes) for f in self.p.fixes.values()
                                              if f.cause == r.cause and first.get(f.id, DAYS) < DAYS])
                      for r in self.p.fixable)
        known = self.p.base_cost + repairs + skipped
        free = [sum(room[w] for w in g) + EPS for g in self.groups]
        for miss, owed in self.sets[max(0, k - self.n_fixes)]:
            if known + miss >= self.best[0] or all(o <= f for o, f in zip(owed, free, strict=True)):
                return known + miss
        return MUST * MUST

    def settle(self, chosen: dict[str, list[str]]) -> dict[str, float]:
        """Hours each person has left once the fixes are chosen, if every fix lands on its first possible day."""
        when = {i: self.first[who, i] for who, items in chosen.items() for i in items}
        room = {who: -sum(self.p.by_id[i].hours for i in items) for who, items in chosen.items()}
        for day in range(DAYS):
            done = {i: d for i, d in when.items() if d < day}
            repairs = self.p.repair_days(tuple(self.p.share_left(done, r.cause) for r in self.p.fixable))
            for who in room:
                room[who] += max(0.0, self.p.build[who][day] - repairs[who][day])
        return room

    def play(self, chosen: dict[str, list[str]], partial: bool):
        """The cheapest order in which everything chosen makes its date, or None."""
        ids = [i for items in chosen.values() for i in items]
        best = None
        for combo in itertools.product(*[_orders(self.p, items) for items in chosen.values()]):
            self.steps += 1
            if self.steps >= self.limit:
                return best
            order = dict(zip(chosen, combo, strict=True))
            finish = simulate(self.p, order)
            if len(finish) < len(ids):
                continue
            score = (round(self.p.cost(finish), 6), -len(ids), sum(finish.values()))
            if best is None or score < best[0]:
                best = score, order, finish
            if partial:
                break
        return best

    def run(self, start: Plan | None) -> Plan:
        if start:
            able = {i.id: self.owners(i) for i in self.items}
            chosen = {w: [i for i in items if w in able.get(i, ())] for w, items in start.order.items()}
            # A good plan to beat from the outset lets the search give up on poor branches early.
            if known := self.play(chosen, partial=False):
                self.best, self.order, self.finish = known
        dropped = sum(self.p.miss_cost(i) for i in self.p.items if i.pin == "out")
        self.walk(0, {q.name: [] for q in self.p.people}, dict(self.room), dropped)
        unmet = [i.id for i in self.p.items if i.pin == "in" and i.id not in self.finish]
        return Plan(self.order, self.finish, self.best[0] - MUST * len(unmet), unmet, self.steps < self.limit)

    def walk(self, k: int, chosen: dict[str, list[str]], room: dict[str, float], skipped: float) -> None:
        self.steps += 1
        if self.steps >= self.limit:
            return
        if k == self.n_fixes:
            room = self.settle(chosen)
        if self.floor(chosen, room, skipped, k) > self.best[0] - 1e-6:
            return
        if k == len(self.items):
            done = self.play(chosen, partial=False)
            if done and done[0] < self.best:
                self.best, self.order, self.finish = done
            return
        item = self.items[k]
        on = {i for items in chosen.values() for i in items}
        open_ids = {i.id for i in self.items[k:]}
        if all(n in on or n in open_ids for n in item.needs):
            for who in sorted(self.owners(item), key=lambda w: (-room[w], w)):
                if room[who] + EPS < item.hours:
                    continue
                chosen[who].append(item.id)
                room[who] -= item.hours
                waits = any(n in open_ids for n in item.needs)
                if k < self.n_fixes or waits or self.play(chosen, partial=True):
                    self.walk(k + 1, chosen, room, skipped)
                chosen[who].pop()
                room[who] += item.hours
        self.walk(k + 1, chosen, room, skipped + self.p.miss_cost(item))


def solve(p: Problem, start: Plan | None = None, limit: int = STEPS) -> Plan:
    return _Search(p, limit).run(start)


def steady(p: Problem, plan: Plan, bad: float, slack: float = 0.02) -> Plan:
    """The same work, shared out so that a bad sprint loses least, for at most `slack` more than the cheapest plan."""
    search = _Search(p)
    ids = sorted(plan.finish, key=lambda i: (i not in p.fixes, -p.miss_cost(p.by_id[i]), i))
    limit = plan.cost * (1 + slack) + EPS + MUST * len(plan.unmet)
    best = (round(p.cost(simulate(p, plan.order, bad)), 6), plan.cost), plan
    tried = 0

    def walk(k: int, chosen: dict[str, list[str]], room: dict[str, float]) -> None:
        nonlocal best, tried
        if tried > STEPS // 20:
            return
        if k == len(ids):
            for combo in itertools.product(*[_orders(p, items) for items in chosen.values()]):
                tried += 1
                order = dict(zip(chosen, combo, strict=True))
                finish = simulate(p, order)
                cost = p.cost(finish)
                if len(finish) == len(ids) and cost <= limit:
                    score = round(p.cost(simulate(p, order, bad)), 6), cost - MUST * len(plan.unmet)
                    if score < best[0]:
                        best = score, replace(plan, order=order, finish=finish, cost=score[1])
            return
        tried += 1
        item = p.by_id[ids[k]]
        for who in search.owners(item):
            if room[who] + EPS >= item.hours:
                walk(k + 1, chosen | {who: chosen[who] + [item.id]}, room | {who: room[who] - item.hours})

    walk(0, {q.name: [] for q in p.people}, search.room)
    return best[1]


def with_pin(p: Problem, item: str, pin: str) -> Problem:
    return replace(p, items=[replace(i, pin=pin) if i.id == item else i for i in p.items])
