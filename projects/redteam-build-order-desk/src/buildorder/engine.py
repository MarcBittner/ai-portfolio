"""Week-by-week model of a testing programme and the search for the best order of builds."""
import math
from collections.abc import Sequence
from dataclasses import dataclass, field

from .model import STAGES, Plan
from .trust import extra_cases

EPS = 1e-6
MOST_OUTCOMES = 6000  # keeps a search on a small shared machine to seconds
LABEL_SHARE = 0.5  # reviewers give at most half their week to double reading for the grader
GRADE = STAGES.index("grade")
RUN = STAGES.index("run")


@dataclass
class Run:
    plan: Plan
    built: dict[str, int]
    live: dict[str, int | None]
    delivered: dict[str, list[float]] = field(default_factory=dict)
    waiting: list[list[float]] = field(default_factory=list)  # per step, per week: scenarios queued before it
    hours: list[list[float]] = field(default_factory=list)  # per step, per week: hours at hand
    used: list[list[float]] = field(default_factory=list)
    label_hours: list[float] = field(default_factory=list)
    finish: dict[str, int | None] = field(default_factory=dict)

    def on_time(self, eid: str) -> bool:
        due = next(e.due for e in self.plan.engagements if e.id == eid)
        return self.finish[eid] is not None and self.finish[eid] <= due

    def kept(self) -> set[str]:
        return {e.id for e in self.plan.engagements if self.on_time(e.id)}


def schedule(plan: Plan, order: Sequence[str], slip: float = 1.0) -> tuple[dict[str, int], dict[str, list[int]]]:
    """Engineers work down the list: each build takes up to its crew, the rest move on to the next one."""
    builds = {b.id: b for b in plan.builds}
    left = {i: builds[i].effort * slip for i in order}
    built: dict[str, int] = {}
    crew: dict[str, list[int]] = {i: [] for i in order}
    for week in range(1, plan.weeks + 1):
        free = sum(e.count for e in plan.engineers if e.from_week <= week)
        for i in order:
            b = builds[i]
            put = 0
            if i not in built and all(built.get(n, week) < week for n in b.needs):
                put = min(free, b.crew, math.ceil(left[i] - EPS))
                free -= put
                left[i] -= put
                if left[i] <= EPS:
                    built[i] = week
            crew[i].append(put)
    return built, crew


def simulate(plan: Plan, built: dict[str, int], boost: str | None = None) -> Run:
    """`boost` lifts one limit altogether: a step's hours, or "hold" for the sandbox requirement."""
    label_left: dict[str, float] = {}
    live: dict[str, int | None] = {}
    for b in plan.builds:
        live[b.id] = built[b.id] + 1 if b.id in built else None
        if b.id in built and b.evidence:
            extra = extra_cases(b.evidence.severe_checked, b.evidence.missed, b.evidence.bar)
            if extra != 0:
                live[b.id] = None
            if extra:
                label_left[b.id] = extra * b.evidence.hours_per_case
    base = [getattr(plan.pools, s).hours * (1e6 if s == boost else 1) for s in STAGES]
    drains = [(STAGES.index(s), h, built.get(b.id, plan.weeks)) for b in plan.builds for s, h in b.drain.items()]
    engagements = plan.engagements
    need = [[getattr(e.hours, s) for s in STAGES] for e in engagements]
    cuts = [(b.id, STAGES.index(b.stage), b.cut, [k for k, e in enumerate(engagements)
                                                 if not b.domains or e.domain in b.domains])
            for b in plan.builds if b.stage and b.cut and b.id in built]
    done = [[0.0] * len(STAGES) for _ in engagements]
    run = Run(plan, built, live, {e.id: [] for e in engagements}, [[] for _ in STAGES], [[] for _ in STAGES],
              [[] for _ in STAGES], finish={e.id: None for e in engagements})
    for week in range(1, plan.weeks + 1):
        for item in [c for c in cuts if (live[c[0]] or week + 1) <= week]:
            _, s, cut, who = item
            for k in who:
                need[k][s] *= 1 - cut
            cuts.remove(item)
        pool = base[:]
        for s, h, until in drains:
            if week <= until:
                pool[s] = max(0.0, pool[s] - h)
        spare = pool[GRADE] * LABEL_SHARE
        labels = 0.0
        for i in list(label_left):
            if week > built[i]:
                take = min(spare, label_left[i])
                spare -= take
                labels += take
                label_left[i] -= take
                if label_left[i] <= EPS:
                    del label_left[i]
                    live[i] = week + 1
        run.label_hours.append(labels)
        order = sorted((k for k, e in enumerate(engagements) if e.start <= week),
                       key=lambda k: (week > engagements[k].due, engagements[k].due))
        for s in range(len(STAGES)):
            left = pool[s] - (labels if s == GRADE else 0)
            waiting = used = 0.0
            for k in order:
                e = engagements[k]
                stock = (done[k][s - 1] if s else e.scope) - done[k][s]
                held = s == RUN and boost != "hold" and any((live[r] or week + 1) > week for r in e.requires)
                move = 0.0 if held else min(stock, left / need[k][s])
                done[k][s] += move
                left -= move * need[k][s]
                used += move * need[k][s]
                waiting += stock - move
            run.waiting[s].append(waiting)
            run.hours[s].append(pool[s])
            run.used[s].append(used + (labels if s == GRADE else 0))
        for k, e in enumerate(engagements):
            run.delivered[e.id].append(done[k][-1])
            if run.finish[e.id] is None and done[k][-1] >= e.scope - EPS:
                run.finish[e.id] = week
    return run


def run(plan: Plan, order: Sequence[str], slip: float = 1.0, boost: str | None = None) -> Run:
    return simulate(plan, schedule(plan, order, slip)[0], boost)


def by_due(plan: Plan, r: Run) -> dict[str, float]:
    return {e.id: r.delivered[e.id][e.due - 1] for e in plan.engagements}


def score(plan: Plan, r: Run) -> tuple:
    """Reports that must hold, then reports kept, then share delivered by the date, then the earliest finishes."""
    kept, got = r.kept(), by_due(plan, r)
    share = round(sum(got[e.id] / e.scope for e in plan.engagements), 2)
    late = plan.weeks + 1
    return (sum(e.must for e in plan.engagements if e.id in kept), len(kept), share,
            -sum(r.finish[e.id] or late for e in plan.engagements))


@dataclass
class Found:
    order: list[str]
    outcomes: int
    complete: bool


def best(plan: Plan) -> list[str]:
    return search(plan).order


def search(plan: Plan) -> Found:
    """Try every order that can still matter: extend each list by one build until nothing more lands in time.

    Two lists that finish the same builds in the same weeks and leave the same engineers free have the same future,
    so only the first is followed. test_best_order_agrees_with_trying_every_order guards the shortcut.
    """
    builds = {b.id: b for b in plan.builds}
    last_due = max(e.due for e in plan.engagements)
    everyone = tuple(sum(e.count for e in plan.engineers if e.from_week <= w) for w in range(1, last_due))
    seen: set[tuple] = set()
    scores: dict[frozenset, tuple] = {}
    top: tuple[tuple, list[str]] | None = None
    todo: list[tuple[list[str], dict[str, int], tuple[int, ...]]] = [([], {}, everyone)]
    while todo:
        order, built, free = todo.pop()
        key = frozenset(built.items())
        if (key, free) in seen:
            continue
        seen.add((key, free))
        if key not in scores:
            if len(scores) >= MOST_OUTCOMES:
                break
            s = scores[key] = score(plan, simulate(plan, built))
            ranked = (*s[:3], -sum(builds[i].effort for i in order), s[3])
            if top is None or ranked > top[0]:
                top = (ranked, order)
        for i, b in builds.items():
            if i in built or not set(b.needs) <= built.keys():
                continue
            left, rest = b.effort, list(free)
            for w in range(max((built[n] for n in b.needs), default=0), len(rest)):
                put = min(rest[w], b.crew, math.ceil(left - EPS))
                rest[w] -= put
                left -= put
                if left <= EPS:
                    todo.append(([*order, i], built | {i: w + 1}, tuple(rest)))
                    break
    return Found(top[1], len(scores), len(scores) < MOST_OUTCOMES)


def ways_out(plan: Plan, order: Sequence[str], eid: str) -> dict[str, int | None]:
    """Largest scope for the same date, and nearest date for the same scope, that cost no other kept report."""
    kept = run(plan, order).kept()

    def holds(**change) -> bool:
        try:
            changed = Plan.model_validate(plan.model_dump() | {"engagements": [
                e.model_dump() | (change if e.id == eid else {}) for e in plan.engagements]})
        except ValueError:
            return False
        return kept | {eid} <= run(changed, order).kept()

    e = next(e for e in plan.engagements if e.id == eid)
    most = math.floor(run(plan, order).delivered[eid][e.due - 1] + EPS)
    return {"scope": most if most >= 1 and holds(scope=most) else None,
            "due": next((w for w in range(e.due + 1, plan.weeks + 1) if holds(due=w)), None)}


def limit(plan: Plan, order: Sequence[str], eid: str) -> dict:
    """The one limit whose removal delivers most of this report by its date, found by removing each in turn."""
    due = next(e.due for e in plan.engagements if e.id == eid)
    now = run(plan, order).delivered[eid][due - 1]
    gains = {b: run(plan, order, boost=b).delivered[eid][due - 1] for b in ("hold", *STAGES)}
    top = max(gains, key=gains.get)
    return {"stage": top if gains[top] > now + 0.5 else None, "would_deliver": math.floor(gains[top] + EPS)}


def slip(plan: Plan, order: Sequence[str]) -> int:
    """Largest overrun on every build, in steps of 10% up to 100%, that loses no report the plan keeps."""
    kept = run(plan, order).kept()
    safe = 0
    for pct in range(10, 101, 10):
        if not kept <= run(plan, order, slip=1 + pct / 100).kept():
            break
        safe = pct
    return safe
