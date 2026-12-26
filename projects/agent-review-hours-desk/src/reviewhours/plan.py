"""Shares out the review hours of one week.

A change may leave without a person only when what a missed defect would cost there, times the chance of one, is within the limit.
The rest need a person who knows the area and did not steer the change. Three questions are answered in order, each as an exact
integer program: hold back the fewest changes that block the release, then the fewest changes at all, then lose the fewest days,
counting the repair to expect from what goes out and the review time itself.
"""
from dataclasses import dataclass, field

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp

from .rates import Evidence
from .tables import Area, Change, Person

DAY = 480  # minutes
MOST_EXTRA = 16  # half hours asked of one person


@dataclass
class Decision:
    change: Change
    kind: str  # person, agent or wait
    person: str | None
    risk: float
    why: str


@dataclass
class Plan:
    decisions: list[Decision] = field(default_factory=list)
    repair_days: float = 0.0
    review_minutes: int = 0
    exact: bool = True


class Overloaded(Exception):
    """The search ran out of time before it had any answer."""


class Infeasible(Exception):
    """No answer exists."""


def risk_of(c: Change, areas: dict[str, Area], e: Evidence) -> float:
    """Days of repair to expect when the change leaves without a person."""
    return (e.flag_right() if c.agent == "flag" else e.hidden(c.area)) * areas[c.area].repair_days


def needs_person(c: Change, areas: dict[str, Area], e: Evidence, limit: float) -> bool:
    return areas[c.area].always or c.agent == "flag" or risk_of(c, areas, e) > limit


def _pairs(changes: list[Change], people: list[Person]) -> list[tuple[int, int]]:
    return [(i, k) for i, c in enumerate(changes) for k, p in enumerate(people) if c.area in p.areas and p.name != c.author]


def _solve(cost, rows, low, high, upper) -> tuple[np.ndarray, bool]:
    r = milp(cost, constraints=LinearConstraint(np.array(rows), low, high) if rows else None, integrality=np.ones(len(cost)),
             bounds=Bounds(0, upper), options={"time_limit": 1.0})
    if r.status == 2:
        raise Infeasible
    if r.x is None:
        raise Overloaded
    return np.round(r.x), r.status == 0


def make_plan(changes: list[Change], area_list: list[Area], people: list[Person], e: Evidence, limit: float) -> Plan:
    areas = {a.name: a for a in area_list}
    must = [needs_person(c, areas, e, limit) for c in changes]
    risk = [risk_of(c, areas, e) for c in changes]
    catch = e.catch_rate(quick=False)
    pairs = _pairs(changes, people)
    taken: dict[int, int] = {}
    exact = True
    if pairs:
        rows, low, high = [], [], []
        for i in range(len(changes)):
            rows.append([1.0 if a == i else 0.0 for a, _ in pairs])
            low.append(0)
            high.append(1)
        for k, p in enumerate(people):
            rows.append([float(changes[a].minutes) if b == k else 0.0 for a, b in pairs])
            low.append(0)
            high.append(p.hours * 60)
        goals = [
            [1.0 if must[a] and changes[a].release else 0.0 for a, _ in pairs],
            [1.0 if must[a] else 0.0 for a, _ in pairs],
            [(-risk[a] * (1 - catch) if must[a] else risk[a] * catch) - changes[a].minutes / DAY for a, _ in pairs],
        ]
        x = np.zeros(len(pairs))
        for n, goal in enumerate(goals):
            try:
                x, sure = _solve(-np.array(goal), rows, low, high, 1)
            except Overloaded:  # what the earlier questions found still holds, so keep it
                sure = False
            exact = exact and sure
            if n < 2:
                rows.append(goal)
                low.append(float(np.dot(goal, x)))
                high.append(np.inf)
        taken = {pairs[j][0]: pairs[j][1] for j in range(len(pairs)) if x[j]}

    plan = Plan(exact=exact)
    for i, c in enumerate(changes):
        if i in taken:
            plan.repair_days += risk[i] * (1 - catch)
            plan.review_minutes += c.minutes
        elif not must[i]:
            plan.repair_days += risk[i]
        kind = "person" if i in taken else "wait" if must[i] else "agent"
        who = people[taken[i]].name if i in taken else None
        plan.decisions.append(Decision(c, kind, who, risk[i], _why(c, kind, areas[c.area], people, risk[i], limit, must[i], catch)))
    return plan


def _days(x: float) -> str:
    return f"{x:.2f}" if x < 1 else f"{x:.1f}"


def _why(c: Change, kind: str, a: Area, people: list[Person], risk: float, limit: float, must: bool, catch: float) -> str:
    reason = ("The agent raised a flag, and a person has to settle it." if c.agent == "flag" else
              f"A person always looks at {a.name}." if a.always else
              f"On the agent's word alone, expect {_days(risk)} days of repair. Your limit is {limit:g}." if must else
              f"Expect {_days(risk)} days of repair, within your limit of {limit:g}.")
    if kind == "person" and not must:
        return f"Allowed on the agent's word, but this review saves {_days(risk * catch)} days and takes {_days(c.minutes / DAY)}."
    if kind != "wait":
        return reason
    know = [p for p in people if c.area in p.areas]
    free = [p for p in know if p.name != c.author]
    if not know:
        return f"{reason} Nobody on the list knows {a.name}."
    if not free:
        return f"{reason} Only {know[0].name} knows {a.name}, and it is their own change."
    return f"{reason} Too few hours left with {' or '.join(p.name for p in free)}."


def missing_hours(changes: list[Change], area_list: list[Area], people: list[Person], e: Evidence,
                  limit: float) -> tuple[dict[str, float] | None, bool]:
    """The extra hours, in halves, that clear each change which blocks the release, and whether they are proven to be the fewest.

    None when hours cannot do it.

    Raises Overloaded when the search runs out of time."""
    areas = {a.name: a for a in area_list}
    must = [c for c in changes if c.release and needs_person(c, areas, e, limit)]
    if not must:
        return {}, True
    pairs, n = _pairs(must, people), len(people)
    if {i for i, _ in pairs} != set(range(len(must))):
        return None, True
    rows = [[1.0 if a == i else 0.0 for a, _ in pairs] + [0.0] * n for i in range(len(must))]
    rows += [[float(must[a].minutes) if b == k else 0.0 for a, b in pairs] + [-30.0 if j == k else 0.0 for j in range(n)]
             for k in range(n)]
    low = [1.0] * len(must) + [-np.inf] * n
    high = [1.0] * len(must) + [p.hours * 60 for p in people]
    cost = np.array([0.0] * len(pairs) + [1.0] * n)
    try:
        x, fewest = _solve(cost, rows, low, high, np.array([1.0] * len(pairs) + [float(MOST_EXTRA)] * n))
    except Infeasible:
        return None, True
    return {p.name: float(h) / 2 for p, h in zip(people, x[len(pairs):], strict=True) if h}, fewest


def usual_ways(changes: list[Change], area_list: list[Area], people: list[Person], e: Evidence) -> tuple[dict, dict]:
    """The two easy answers, priced with the same rates: get through everything by Friday, or trust the agent throughout."""
    areas = {a.name: a for a in area_list}
    out = [c for c in changes if c.agent == "pass"]
    risk = sum(risk_of(c, areas, e) for c in out)
    need, have = sum(c.minutes for c in changes), sum(p.hours for p in people) * 60
    pace = min(1.0, have / need) if need else 1.0
    all_risk = sum(risk_of(c, areas, e) for c in changes)
    return (
        {"pace": pace, "out": len(changes), "wait": 0, "repair_days": all_risk * (1 - e.catch_at(pace))},
        {"out": len(out), "wait": len(changes) - len(out), "repair_days": risk},
    )
