"""Week-by-week schedule of one bench. Everything the desk says about a date comes from here."""
import calendar
from collections import defaultdict
from datetime import date, timedelta

from benchdesk.models import Engagement, Plan

WEEKS = 13  # shown on the board
HORIZON = 52  # work that is not done by then counts as never
NEVER = 99
TIER = {"front": 0, "date": 1, "paused": 2}
EPS = 1e-6


def overlap(a: float, b: float) -> float:
    """Shared hours of two 8-hour working days at the given UTC offsets."""
    apart = abs(a - b) % 24
    return max(0.0, 8 - min(apart, 24 - apart))


def add_months(d: date, n: int) -> date:
    y, m = divmod(d.year * 12 + d.month - 1 + n, 12)
    return date(y, m + 1, min(d.day, calendar.monthrange(y, m + 1)[1]))


def say(d: date) -> str:
    return f"{d.day} {d:%b}"


def num(x: float) -> str:
    return f"{x:.1f}".rstrip("0").rstrip(".")


class Bench:
    """A plan flattened to lists, so that thousands of variants can be scheduled quickly."""

    def __init__(self, plan: Plan, groups: list[Engagement] | None = None):
        self.plan, r = plan, plan.rules
        self.groups = plan.committed if groups is None else groups
        self.names = [e.name for e in plan.engineers]
        self.caps = [[0.0 if w + 1 in e.out_weeks else e.hours for w in range(WEEKS)] for e in plan.engineers]
        self.hours = [e.hours for e in plan.engineers]
        self.packages, self.group_of, self.before, self.need, self.refusal = [], [], [], [], []
        for gi, g in enumerate(self.groups):
            first = len(self.packages)
            at = {p.name: first + i for i, p in enumerate(g.packages)}
            for p in g.packages:
                self.packages.append(p)
                self.group_of.append(gi)
                self.before.append([at[a] for a in p.after])
                need, refusal = [], []
                for e in plan.engineers:
                    shared = overlap(e.utc_offset, g.utc_offset)
                    hours = p.hours + (r.handover_hours if p.started and p.owner != e.name else 0)
                    if p.skill in e.lead:
                        n, no = hours, ""
                    elif p.skill in e.learning:
                        n, no = hours * r.learning_factor, ""
                    else:
                        n, no = None, f"{e.name} does not do {p.skill}"
                    if n is not None and p.customer_facing and shared < r.min_overlap:
                        n, no = None, f"{e.name} shares only {num(shared)} h a day with {g.customer}"
                    need.append(n)
                    refusal.append(no)
                self.need.append(need)
                self.refusal.append(refusal)
        self.owners = [self.names.index(p.owner) if p.owner else -1 for p in self.packages]
        self.places = [g.place for g in self.groups]
        self.ready = [ready_by(g, r.test_days) for g in self.groups]
        # A date that was renegotiated keeps its old place in the queue, so agreeing to it changes nothing else.
        self.queue = [g.queue_date or r_by for g, r_by in zip(self.groups, self.ready, strict=True)]
        self.members = [[i for i, g in enumerate(self.group_of) if g == gi] for gi in range(len(self.groups))]

    def simulate(self, owners: list[int], places: list[str], log: dict | None = None) -> list[int | None]:
        """Finish week (from 0) of each package. `log` collects hours by (engineer, week)."""
        rank = sorted(range(len(self.groups)), key=lambda g: (TIER[places[g]], self.queue[g], g))
        left, finish = [0.0] * len(owners), [None] * len(owners)
        queue: list[list[int]] = [[] for _ in self.names]
        for g in rank:
            for p in self.members[g]:
                need = self.need[p][owners[p]] if owners[p] >= 0 else None
                if need is not None:
                    left[p] = need
                    queue[owners[p]].append(p)
        busy = [e for e, q in enumerate(queue) if q]
        switch, limit, group_of = self.plan.rules.switch_hours, self.plan.rules.max_parallel, self.group_of
        for w in range(HORIZON):
            moved = False
            for e in busy:
                cap = self.caps[e][w] if w < WEEKS else self.hours[e]
                if cap <= 0:
                    continue
                seen: list[int] = []
                for p in queue[e]:
                    for b in self.before[p]:
                        if finish[b] is None or finish[b] >= w:
                            break
                    else:
                        g = group_of[p]
                        if g not in seen:
                            if len(seen) == limit:
                                continue
                            cost = switch if seen else 0
                            if cap - cost <= EPS:
                                break
                            cap -= cost
                            seen.append(g)
                            if log is not None and cost:
                                log[e, w].append((-1, cost))
                        take = min(cap, left[p])
                        left[p] -= take
                        cap -= take
                        moved = True
                        if log is not None:
                            log[e, w].append((p, take))
                        if left[p] <= EPS:
                            finish[p] = w
                        if cap <= EPS:
                            break
                if seen:
                    queue[e] = [p for p in queue[e] if finish[p] is None]
            busy = [e for e in busy if queue[e]]
            if not busy or (not moved and w >= WEEKS):
                break
        return finish

    def group_finish(self, finish: list[int | None]) -> list[int | None]:
        return [None if any(finish[p] is None for p in m) else max(finish[p] for p in m) for m in self.members]

    def late(self, g: int, week: int | None) -> int:
        """Months missed for a renewal date, weeks missed for any other."""
        if week is None:
            return NEVER
        done = friday(self.plan, week)
        if done <= self.ready[g]:
            return 0
        if self.groups[g].date_type != "renewal":
            return -((self.ready[g] - done).days // 7)
        n = 1
        while add_months(self.groups[g].due, n) - self._lead(g) < done:
            n += 1
        return n

    def label(self, g: int) -> str:
        x = self.groups[g]
        if x.kind == "product":
            return x.title
        return x.customer if sum(y.customer == x.customer for y in self.groups) == 1 else f"{x.customer}: {x.title}"

    def _lead(self, g: int) -> timedelta:
        return self.groups[g].due - self.ready[g]

    def cost(self, g: int, late: int) -> float:
        each = self.groups[g].miss_cost
        return each * min(late, 1 if self.groups[g].date_type == "fixed" else 12)


def ready_by(g: Engagement, test_days: int) -> date:
    return g.due - timedelta(days=g.notice_days + test_days) if g.date_type == "renewal" else g.due


def friday(plan: Plan, week: int) -> date:
    return plan.start + timedelta(days=7 * week + 4)


def run(plan: Plan) -> dict:
    b = Bench(plan)
    return describe(b, b.owners, b.places)


def describe(b: Bench, owners: list[int], places: list[str], ask: int | None = None) -> dict:
    log: dict[tuple[int, int], list[tuple[int, float]]] = defaultdict(list)
    finish = b.simulate(owners, places, log)
    done = b.group_finish(finish)
    weeks_of: dict[int, dict[int, float]] = defaultdict(dict)
    for (_, w), parts in log.items():
        for p, h in parts:
            if p >= 0:
                weeks_of[p][w + 1] = round(h, 1)
    out = []
    for i, g in enumerate(b.groups):
        late = b.late(i, done[i])
        last_ok = (b.ready[i] - b.plan.start).days
        lands = None
        if done[i] is not None:
            lands = add_months(g.due, late) if g.date_type == "renewal" else max(g.due, friday(b.plan, done[i]))
        blocked = [f"{b.packages[p].name}: {b.refusal[p][owners[p]]}" for p in b.members[i]
                   if b.need[p][owners[p]] is None]
        out.append({
            "id": g.id, "label": b.label(i), "customer": g.customer, "title": g.title, "kind": g.kind, "date_type": g.date_type,
            "due": g.due, "ready_by": b.ready[i], "ready_week": (last_ok - 4) // 7 + 1, "promised": g.promised,
            "place": places[i], "finish_week": None if done[i] is None else done[i] + 1,
            "finish": None if done[i] is None else friday(b.plan, done[i]), "windows_late": late, "lands_on": lands,
            "slack_weeks": None if done[i] is None else (last_ok - 4) // 7 - done[i],
            "cost": b.cost(i, late), "blocked": blocked,
            "why": _why(b, i, owners, finish, log, ask) if late and not blocked else "",
            "packages": [{"name": b.packages[p].name, "skill": b.packages[p].skill, "owner": b.names[owners[p]],
                          "hours": b.need[p][owners[p]], "finish_week": None if finish[p] is None else finish[p] + 1,
                          "weeks": weeks_of[p]} for p in b.members[i]],
        })
    people = []
    for e, eng in enumerate(b.plan.engineers):
        cells = []
        for w in range(WEEKS):
            hours: dict[str, float] = {}
            for p, h in log.get((e, w), []):
                if p >= 0:
                    key = b.groups[b.group_of[p]].id
                    hours[key] = round(hours.get(key, 0) + h, 1)
            switch = sum(h for p, h in log.get((e, w), []) if p < 0)
            cells.append({"cap": b.caps[e][w], "out": w + 1 in eng.out_weeks, "switch": switch,
                          "parts": [{"id": k, "hours": h} for k, h in hours.items()],
                          "free": round(max(0, b.caps[e][w] - switch - sum(hours.values())), 1)})
        room = next((w + 1 for w, c in enumerate(cells) if c["cap"] and c["free"] >= c["cap"] / 2), None)
        people.append({"name": eng.name, "city": eng.city, "cells": cells, "first_free_week": room})
    mix: dict[str, float] = defaultdict(float)
    for (_, w), parts in log.items():
        for p, h in parts:
            if p >= 0 and w < WEEKS:
                mix[b.groups[b.group_of[p]].kind] += h
    return {"engagements": out, "engineers": people, "mix": {k: round(v) for k, v in mix.items()},
            "broken": sum(1 for x in out if x["promised"] and x["windows_late"])}


def _why(b: Bench, g: int, owners: list[int], finish: list[int | None], log: dict, ask: int | None) -> str:
    """Follow the last package back to where time was lost to other work, leave, or its own size."""
    p = max(b.members[g], key=lambda p: NEVER if finish[p] is None else finish[p])
    chain = [p]
    while b.before[p]:
        p = max(b.before[p], key=lambda q: NEVER if finish[q] is None else finish[q])
        chain.append(p)
    lost: dict[tuple[int, int], float] = defaultdict(float)
    leave: dict[int, int] = defaultdict(int)
    for p in chain:
        e, start = owners[p], max((finish[q] + 1 for q in b.before[p]), default=0) if b.before[p] else 0
        for w in range(start, finish[p] + 1 if finish[p] is not None else WEEKS):
            for q, h in log.get((e, w), []):
                if q == p:
                    break
                if q >= 0 and b.group_of[q] != g:
                    lost[e, b.group_of[q]] += h
            if w < WEEKS and b.caps[e][w] == 0:
                leave[e] += 1
    if any(k == ask for _, k in lost):
        lost = {x: h for x, h in lost.items() if x[1] == ask}
    said = [f"{b.names[e]} spends {num(h)} h on {b.label(k)} first"
            for (e, k), h in sorted(lost.items(), key=lambda x: -x[1])[:2]]
    said += [f"{b.names[e]} is out {n} week{'s' * (n > 1)}" for e, n in leave.items()]
    if not said:
        path = " then ".join(f"{b.packages[p].name} ({num(b.need[p][owners[p]])} h, {b.names[owners[p]]})"
                             for p in reversed(chain))
        said = [f"the work alone takes that long: {path}"]
    return "; ".join(said)
