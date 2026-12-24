"""Who can read the code. Reviewers and code areas form a flow network: hours run from a person to areas they know.

Counting a team's hours in one pot hides the usual problem, one person being the only reader of an area.
"""
from collections import defaultdict
from dataclasses import dataclass, field
from itertools import combinations

import networkx as nx

from .intake import Reviewer

Areas = dict[tuple[str, str], float]


@dataclass(frozen=True)
class Loan:
    reviewer: str
    team: str
    area: str
    hours: float


@dataclass
class Need:
    """Weekly hours a team needs by (team, area): at its present or lower scope, and if it may widen."""
    team: str
    hold: Areas
    widen: Areas | None


@dataclass
class Cover:
    need: float
    covered: float
    short: float
    gaps: dict[str, float] = field(default_factory=dict)
    plan: dict[tuple[str, str], dict[str, float]] = field(default_factory=dict)


class LoanError(ValueError):
    pass


def check_loans(people: list[Reviewer], loans: list[Loan]) -> dict[str, float]:
    by_name = {p.name: p for p in people}
    lent: dict[str, float] = defaultdict(float)
    for loan in loans:
        p = by_name.get(loan.reviewer)
        if not p:
            raise LoanError(f"{loan.reviewer} is not in the reviewer list")
        if loan.hours <= 0 or loan.hours * 2 != int(loan.hours * 2):
            raise LoanError("Loans are made in half hours, from 0.5 up")
        if p.team == loan.team:
            raise LoanError(f"{p.name} already reviews for their own team")
        lent[p.name] += loan.hours
        if lent[p.name] > p.hours:
            raise LoanError(f"{p.name} only has {p.hours:g} h a week for review")
        if loan.area not in p.areas:
            raise LoanError(f"{p.name} does not know {loan.area}")
    return lent


def _network(needs: Areas, people: list[Reviewer], spare: dict[str, float], own_team_only: bool,
             stay_home: frozenset[str] = frozenset()) -> nx.DiGraph:
    g = nx.DiGraph()
    g.add_node("in")
    g.add_node("out")
    for p in people:
        g.add_edge("in", ("person", p.name), capacity=int(spare[p.name] * 2), weight=0)
    for (team, area), hours in needs.items():
        g.add_edge(("area", team, area), "out", capacity=int(hours * 2), weight=0)
        for p in people:
            if area in p.areas and (p.team == team or not (own_team_only or p.name in stay_home)):
                g.add_edge(("person", p.name), ("area", team, area), capacity=int(hours * 2), weight=int(p.team != team))
    return g


def _flows(g: nx.DiGraph) -> dict[tuple[str, str], dict[str, float]]:
    plan: dict[tuple[str, str], dict[str, float]] = defaultdict(dict)
    for node, out in nx.max_flow_min_cost(g, "in", "out").items():
        if node[0] == "person":
            for (_, team, area), units in out.items():
                if units:
                    plan[(team, area)][node[1]] = units / 2
    return plan


def cover(team: str, needs: Areas, people: list[Reviewer], loans: list[Loan]) -> Cover:
    lent = check_loans(people, loans)
    own = [p for p in people if p.team == team]
    plan: dict[tuple[str, str], dict[str, float]] = defaultdict(dict)
    left = dict(needs)
    for loan in loans:
        key = (loan.team, loan.area)
        used = min(loan.hours, left.get(key, 0))
        if used:
            left[key] -= used
            plan[key][loan.reviewer] = plan[key].get(loan.reviewer, 0) + used
    for key, readers in _flows(_network(left, own, {p.name: p.hours - lent.get(p.name, 0) for p in own}, True)).items():
        plan[key].update(readers)
    need = sum(needs.values())
    gaps = {a: h - sum(plan[(t, a)].values()) for (t, a), h in needs.items() if h > sum(plan[(t, a)].values())}
    short = sum(gaps.values())
    return Cover(need, need - short, short, gaps, dict(plan))


def suggest(teams: list[Need], people: list[Reviewer]) -> list[Loan]:
    """First cover as many hours as possible at today's scope, then let as many teams widen as that leaves room for.

    A team's hours already covered are never given up for another team's widening.
    """
    spare = {p.name: p.hours for p in people}
    base_need = {k: h for t in teams for k, h in t.hold.items() if h}
    base = _flows(_network(base_need, people, spare, False))
    base_cover = {k: sum(base.get(k, {}).values()) for k in base_need}

    def with_widened(names: tuple[str, ...]) -> Areas:
        merged = {k: h for k, h in base_cover.items() if h and k[0] not in names}
        for t in teams:
            if t.team in names:
                merged.update({k: h for k, h in t.widen.items() if h})
        return merged

    def fits(needs: Areas, stay_home: frozenset[str] = frozenset()) -> bool:
        total = sum(needs.values())
        if total > sum(spare.values()):
            return False
        return nx.maximum_flow_value(_network(needs, people, spare, False, stay_home), "in", "out") == int(total * 2)

    home = {p.name: p.team for p in people}

    def loans_for(needs: Areas) -> list[Loan]:
        def solve(stay_home: frozenset[str]) -> list[Loan]:
            plan = _flows(_network(needs, people, spare, False, stay_home))
            return [Loan(who, team, area, h) for (team, area), readers in sorted(plan.items())
                    for who, h in sorted(readers.items()) if home[who] != team]

        # One person lending three hours beats three lending one each, so small lenders are released where possible.
        stay_home: frozenset[str] = frozenset()
        loans, kept = solve(stay_home), set()
        while waiting := {x.reviewer for x in loans} - kept:
            who = min(waiting, key=lambda w: (sum(x.hours for x in loans if x.reviewer == w), w))
            if fits(needs, stay_home | {who}):
                stay_home |= {who}
                loans = solve(stay_home)
            else:
                kept.add(who)
        return loans

    able = [t.team for t in teams if t.widen is not None and fits(with_widened((t.team,)))]
    for size in range(len(able), 0, -1):
        needs = [with_widened(names) for names in combinations(able, size)]
        options = [loans_for(n) for n in needs if fits(n)]
        if options:
            return min(options, key=lambda loans: sum(x.hours for x in loans))
    return loans_for(with_widened(()))
