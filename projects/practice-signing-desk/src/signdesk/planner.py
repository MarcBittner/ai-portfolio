"""Which proposals to sign, and when each starts, so that nobody is sold twice.

Own salaries are paid whether or not a deal is signed. So the plan with the best contribution wins: fees minus contractor
cost. The margin floor is checked for each deal at full cost, before the plan is searched.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from .practice import WEEKS, Practice, Proposal

MAX_STEPS = 20_000
EPS = 1e-6


@dataclass
class Plan:
    starts: dict[str, int]
    fees: float
    contractor_cost: float
    contractor_hours: dict[str, float]
    use: dict[str, list[float]]
    proven: bool = True

    @property
    def contribution(self) -> float:
        return self.fees - self.contractor_cost


def cost(p: Practice, d: Proposal) -> float:
    return sum(h * p.role(r).cost for r, h in d.hours.items())


def margin(p: Practice, d: Proposal) -> float:
    return (d.fee - cost(p, d)) / d.fee


def price_for_floor(p: Practice, d: Proposal) -> int:
    return math.ceil(cost(p, d) / (1 - p.margin_floor / 100) / 1000 - EPS) * 1000


def free_hours(p: Practice) -> dict[str, list[float]]:
    return {r.name: [r.people * r.hours - sum(x.hours.get(r.name, 0) for x in p.running if w < x.weeks_left)
                     for w in range(WEEKS)] for r in p.roles}


def windows(p: Practice, d: Proposal) -> list[int]:
    if d.signed:
        return [d.signed]
    if margin(p, d) * 100 < p.margin_floor - EPS:
        return []
    return [s for s in range(d.earliest, d.latest + 1) if s + d.weeks - 1 <= WEEKS]


def _place(use: dict[str, list[float]], d: Proposal, start: int, sign: int = 1) -> None:
    for r, h in d.hours.items():
        for w in range(start - 1, min(start - 1 + d.weeks, WEEKS)):
            use[r][w] += sign * h / d.weeks


def _gap(p: Practice, free: dict[str, list[float]], use: dict[str, list[float]]) -> dict[str, float] | None:
    """Contractor hours for each role, or None when one week needs more than contractors can give."""
    out = {}
    for r in p.roles:
        total = 0.0
        for f, u in zip(free[r.name], use[r.name], strict=True):
            over = u - f
            if over > EPS:
                if over > r.contractor_hours + EPS:
                    return None
                total += over
        out[r.name] = total
    return out


def _blank(p: Practice) -> dict[str, list[float]]:
    return {r.name: [0.0] * WEEKS for r in p.roles}


def solve(p: Practice, starts: dict[str, int | None]) -> Plan | None:
    """The plan for given starts, or None when it does not fit."""
    use, fees = _blank(p), 0.0
    chosen = {n: s for n, s in starts.items() if s}
    for name, s in chosen.items():
        d = p.proposal(name)
        if s + d.weeks - 1 > WEEKS:
            return None
        _place(use, d, s)
        fees += d.fee
    gap = _gap(p, free_hours(p), use)
    if gap is None:
        return None
    return Plan(chosen, fees, sum(h * p.role(r).contractor_rate for r, h in gap.items()), gap, use)


class _Grid:
    """Roles by weeks as arrays, so that one trial placement is one subtraction."""

    def __init__(self, p: Practice):
        self.p, self.names = p, [r.name for r in p.roles]
        free = free_hours(p)
        self.free = np.array([free[n] for n in self.names])
        self.limit = np.array([[r.contractor_hours] for r in p.roles]) + EPS
        self.rate = np.array([r.contractor_rate for r in p.roles])

    def shape(self, d: Proposal, start: int) -> np.ndarray:
        a = np.zeros((len(self.names), WEEKS))
        a[:, start - 1:start - 1 + d.weeks] = np.array([[d.hours.get(n, 0) / d.weeks] for n in self.names])
        return a

    def spent(self, use: np.ndarray) -> float | None:
        """Contractor cost of this use, or None when a week needs more than contractors can give."""
        over = np.maximum(use - self.free, 0)
        return None if (over > self.limit).any() else float(over.sum(axis=1) @ self.rate)


def recommend(p: Practice, must: str | None = None) -> Plan | None:
    """The best plan, by branch and bound. None when the signed deals, or the one that must be signed, do not fit."""
    grid, options = _Grid(p), []
    for d in p.proposals:
        weeks = [s for s in range(d.earliest, d.latest + 1) if s + d.weeks - 1 <= WEEKS] if d.name == must and not d.signed \
            else windows(p, d)
        options.append((d, [(s, grid.shape(d, s)) for s in weeks], bool(d.signed or d.name == must)))
    options.sort(key=lambda o: (not o[2], -o[0].fee))
    rest = [sum(o[0].fee for o in options[i:] if o[1]) for i in range(len(options) + 1)]
    best, steps = None, 0

    def walk(i: int, use: np.ndarray, fees: float, spent: float, starts: dict[str, int]) -> None:
        nonlocal best, steps
        steps += 1
        if steps > MAX_STEPS or best is not None and fees - spent + rest[i] <= best[0] + EPS:
            return
        if i == len(options):
            best = (fees - spent, dict(starts))
            return
        d, weeks, fixed = options[i]
        for s, shape in weeks:
            cost_now = grid.spent(use + shape)
            if cost_now is not None:
                walk(i + 1, use + shape, fees + d.fee, cost_now, {**starts, d.name: s})
        if not fixed:
            walk(i + 1, use, fees, spent, starts)

    nothing = np.zeros_like(grid.free)
    opening = grid.spent(nothing)
    if opening is None:
        return None
    # Running work alone may already need contractors; that cost is the same in every plan but must be counted.
    walk(0, nothing, 0.0, opening, {})
    if best is None:
        return None
    plan = solve(p, best[1])
    if steps > MAX_STEPS:
        rough = biggest_first(p) if must is None else None
        plan = rough if rough and rough.contribution > plan.contribution else plan
        plan.proven = False
    return plan


def biggest_first(p: Practice) -> Plan | None:
    """What a practice gets by signing the largest fee first and fitting in what is left."""
    starts = {d.name: d.signed for d in p.proposals if d.signed}
    for d in sorted(p.proposals, key=lambda d: -d.fee):
        if d.signed:
            continue
        s = next((s for s in windows(p, d) if solve(p, {**starts, d.name: s})), None)
        if s:
            starts[d.name] = s
    return solve(p, starts)


def sign_anyway(p: Practice, name: str) -> Plan | None:
    p.proposal(name)
    return recommend(p, must=name)


def hire_values(p: Practice) -> list[dict]:
    now = recommend(p)
    out = []
    for i, r in enumerate(p.roles):
        roles = [x.model_copy(update={"people": x.people + 1}) if j == i else x for j, x in enumerate(p.roles)]
        more = recommend(p.model_copy(update={"roles": roles}))
        if now is None or more is None:
            continue
        salary = r.hours * r.cost * WEEKS
        gain = more.contribution - now.contribution
        out.append({"role": r.name, "gain": round(gain), "salary": round(salary), "worth_it": gain > salary,
                    "proven": now.proven and more.proven,
                    "signs": [n for n in more.starts if n not in now.starts],
                    "drops": [n for n in now.starts if n not in more.starts]})
    return out


def shortage(p: Practice, starts: dict[str, int]) -> dict[str, list[float]]:
    """Hours missing in each week after the contractors we already count on."""
    use, free = _blank(p), free_hours(p)
    for n, s in starts.items():
        _place(use, p.proposal(n), s)
    return {r.name: [max(0.0, u - f - r.contractor_hours) for f, u in zip(free[r.name], use[r.name], strict=True)]
            for r in p.roles}


def _moves(p: Practice, signed: list[Proposal]) -> tuple[int, int, dict[str, int]] | None:
    """The gentlest later starts that fit: fewest weeks beyond what clients agreed, then fewest weeks moved."""
    grid, best, steps = _Grid(p), None, 0

    def walk(i: int, use: np.ndarray, moved: int, beyond: int, chosen: dict[str, int]) -> None:
        nonlocal best, steps
        steps += 1
        if steps > MAX_STEPS or best is not None and (beyond, moved) >= best[:2]:
            return
        if i == len(signed):
            best = (beyond, moved, chosen)
            return
        d = signed[i]
        for s in range(d.signed, WEEKS - d.weeks + 2):
            now = use + grid.shape(d, s)
            if grid.spent(now) is not None:
                walk(i + 1, now, moved + s - d.signed, beyond + max(0, s - max(d.latest, d.signed)), {**chosen, d.name: s})

    nothing = np.zeros_like(grid.free)
    if grid.spent(nothing) is not None:
        walk(0, nothing, 0, 0, {})
    return best


def repairs(p: Practice) -> list[dict]:
    """Ways out when signed work no longer fits: move starts, buy contractor hours, or release one client."""
    signed = [d for d in p.proposals if d.signed]
    starts, out = {d.name: d.signed for d in signed}, []
    # Each price is the change against the plan as it was signed: its fees, less the contractors it can already get.
    use, free = _blank(p), free_hours(p)
    for d in signed:
        _place(use, d, d.signed)
    counted = sum(min(max(0.0, u - f), r.contractor_hours) * r.contractor_rate
                  for r in p.roles for f, u in zip(free[r.name], use[r.name], strict=True))
    best = _moves(p, signed)
    if best:
        out.append({"kind": "move", "starts": {n: s for n, s in best[2].items() if s != starts[n]}, "weeks": best[1],
                    "beyond": best[0], "cost": round(solve(p, best[2]).contractor_cost - counted)})
    short = shortage(p, starts)
    need = {r: math.ceil(max(w) - EPS) for r, w in short.items() if max(w) > EPS}
    if need and all(p.role(r).contractor_rate for r in need):
        out.append({"kind": "contractors", "hours_a_week": need,
                    "cost": round(sum(sum(short[r]) * p.role(r).contractor_rate for r in need))})
    release = []
    for d in signed:
        rest = solve(p, {n: s for n, s in starts.items() if n != d.name})
        if rest:
            release.append({"kind": "release", "name": d.name, "fee": round(d.fee),
                            "cost": round(d.fee + rest.contractor_cost - counted)})
    out += sorted(release, key=lambda x: x["cost"])[:1]
    return sorted(out, key=lambda x: x["cost"])
