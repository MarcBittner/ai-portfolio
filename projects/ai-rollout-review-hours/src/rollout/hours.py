"""Who can read the code. Reviewers and code areas form a flow network: hours run from a person to areas they know.

Counting a team's hours in one pot hides the usual problem, one person being the only reader of an area.
"""
from collections import defaultdict
from dataclasses import dataclass, field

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


def _place(needs: Areas, spare: dict[str, int], given: dict[tuple[str, str], dict[str, int]],
           knows: dict[tuple[str, str], list[str]]) -> bool:
    """Adds needs, in half hours, to a plan already made. People are moved between areas where that makes room."""
    for wanted, hours in needs.items():
        left = int(hours * 2)
        while left:
            covers: dict[str, tuple[str, str]] = {}
            freed_by: dict[tuple[str, str], str] = {}
            queue, last = [wanted], None
            for area in queue:
                for who in knows[area]:
                    if who in covers:
                        continue
                    covers[who] = area
                    if spare[who]:
                        last = who
                        break
                    for other, readers in given.items():
                        if readers.get(who) and other != wanted and other not in freed_by:
                            freed_by[other] = who
                            queue.append(other)
                if last:
                    break
            if not last:
                return False
            moves, who = [], last
            while (area := covers[who]) != wanted:
                moves.append((who, area, freed_by[area]))
                who = freed_by[area]
            units = min([left, spare[last], *(given[area][out] for _, area, out in moves)])
            spare[last] -= units
            for into, area, out in moves:
                given[area][into] = given[area].get(into, 0) + units
                given[area][out] -= units
            readers = given.setdefault(wanted, {})
            readers[who] = readers.get(who, 0) + units
            left -= units
    return True


def _most_that_fit(able: list[Need], base: Areas, extra_cost: dict[str, float], spare: dict[str, int],
                   knows: dict[tuple[str, str], list[str]]) -> list[Need]:
    """The largest set of teams that can widen together; among equals, the one with the fewest hours to borrow."""
    given: dict[tuple[str, str], dict[str, int]] = {}
    spare = dict(spare)
    _place(base, spare, given, knows)
    best: list[Need] = []
    best_cost = 0.0

    def search(i: int, chosen: list[Need], cost: float, spare: dict[str, int], given: dict) -> None:
        nonlocal best, best_cost
        if len(chosen) > len(best) or (len(chosen) == len(best) and cost < best_cost):
            best, best_cost = chosen, cost
        if i == len(able) or len(chosen) + len(able) - i < len(best):
            return
        t = able[i]
        more = {k: h - base.get(k, 0) for k, h in t.widen.items()}
        spare_then, given_then = dict(spare), {k: dict(v) for k, v in given.items()}
        if _place(more, spare_then, given_then, knows):
            search(i + 1, [*chosen, t], cost + extra_cost[t.team], spare_then, given_then)
        search(i + 1, chosen, cost, spare, given)

    search(0, [], 0.0, spare, given)
    return best


def suggest(teams: list[Need], people: list[Reviewer]) -> list[Loan]:
    """First cover as many hours as possible at today's scope, then let as many teams widen as that leaves room for.

    A team's hours already covered are never given up, and a team that can widen with its own people keeps them for that.
    """
    spare = {p.name: p.hours for p in people}
    units = {p.name: int(p.hours * 2) for p in people}
    home = {p.name: p.team for p in people}
    own_short = {t.team: cover(t.team, t.widen, people, []).short for t in teams if t.widen is not None}
    base_need = {k: h for t in teams for k, h in (t.hold if own_short.get(t.team) != 0 else t.widen).items() if h}
    base = _flows(_network(base_need, people, spare, False))
    needs = {k: sum(base[k].values()) for k in base_need if k in base}

    def knowing(stay_home: frozenset[str] = frozenset()) -> dict[tuple[str, str], list[str]]:
        keys = {*base_need, *(k for t in teams for k in t.widen or ())}
        return {(team, area): [p.name for p in people if area in p.areas and (p.team == team or p.name not in stay_home)]
                for team, area in keys}

    able = [t for t in teams if own_short.get(t.team)]
    for t in _most_that_fit(able, needs, own_short, units, knowing()):
        needs.update({k: h for k, h in t.widen.items() if h})

    def solve(stay_home: frozenset[str]) -> list[Loan]:
        plan = _flows(_network(needs, people, spare, False, stay_home))
        return [Loan(who, team, area, h) for (team, area), readers in sorted(plan.items())
                for who, h in sorted(readers.items()) if home[who] != team]

    # One person lending three hours beats three lending one each, so small lenders are released where possible.
    stay_home: frozenset[str] = frozenset()
    loans, tried = solve(stay_home), set()
    while waiting := {x.reviewer for x in loans} - tried:
        for who in sorted(waiting, key=lambda w: (sum(x.hours for x in loans if x.reviewer == w), w)):
            if _place(needs, dict(units), {}, knowing(stay_home | {who})):
                stay_home |= {who}
        tried |= waiting
        loans = solve(stay_home)
    return loans
