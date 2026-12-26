"""The cheapest use of a limited treatment on one voyage, over many possible oceans that fit the forecast."""
import math
from dataclasses import dataclass

import numpy as np

from .model import Costs, Port, Ship
from .ocean import Ocean, slime_after

LEVELS = ["off", "low", "medium", "high"]
UNITS = [0, 1, 2, 4]  # treatment units for each day at rest
SETTLES = 20.0  # percent of slime from which barnacles take hold
HAZARD = 0.12  # chance a day of barnacles at full cover
WASH = 0.03  # share of slime worn off for each day at sea
DRAG = 0.15  # extra fuel at full cover
OCEANS = 64


def scenarios(stays: int) -> np.ndarray:
    """The same draws each time, in mirrored pairs, so two plans differ by the plan and not by luck."""
    half = np.random.default_rng(11).standard_normal((OCEANS // 2, stays))
    return np.concatenate([half, -half])


def excess(start, k, days):
    """Percent-days above the level at which barnacles settle."""
    start, k = np.broadcast_arrays(np.asarray(start, float), np.asarray(k, float))
    r = np.maximum(k / 100, 1e-12)
    wait = np.where(start >= SETTLES, 0.0, np.log((100 - np.minimum(start, SETTLES)) / (100 - SETTLES)) / r)
    wait = np.minimum(wait, days)
    top = 100 - np.maximum(start, SETTLES)
    left = days - wait
    out = (100 - SETTLES) * left - top / r * -np.expm1(-r * left)
    # With no growth the division above loses its digits.
    still = np.maximum(start - SETTLES, 0) * days
    return np.maximum(np.where(k > 1e-6, out, still), 0.0)


def sea_cost(slime, days, fuel, costs: Costs):
    if days == 0:
        return slime * 0.0
    return days * fuel * costs.fuel_price * DRAG * slime / 100 * -math.expm1(-WASH * days) / (WASH * days)


def months(ship: Ship) -> list[int]:
    out, day = [], 0
    for s in ship.stays:
        out.append((ship.month - 1 + day // 30) % 12 + 1)
        day += s.days + s.sea
    return out


@dataclass
class StayPlan:
    port: str
    month: int
    days: int
    sea: int
    dose: str
    limit: str
    slime: float
    untreated: float
    # Cost of the best voyage that uses this dose here; None when a port rule or the supply forbids it.
    other: dict[str, float | None]


@dataclass
class Plan:
    ship: str
    cost: float
    risk: float
    units: int
    budget: int
    timer: float
    timer_dose: str
    untreated: float
    untreated_risk: float
    stays: list[StayPlan]


def step(ship: Ship, i: int, slime, danger, cost, growth, costs: Costs):
    """One stay and the sea leg after it. Works on one plan or on many at once."""
    stay = ship.stays[i]
    danger = danger + HAZARD * excess(slime, growth, stay.days) / (100 - SETTLES)
    slime = slime_after(slime, growth, stay.days)
    cost = cost + sea_cost(slime, stay.sea, ship.fuel, costs)
    return slime, slime * math.exp(-WASH * stay.sea), danger, cost


def follow(ship: Ship, doses: list[int], growth: np.ndarray, costs: Costs):
    slime, danger, cost, seen = np.full(OCEANS, float(ship.slime)), 0.0, 0.0, []
    for i, d in enumerate(doses):
        top, slime, danger, cost = step(ship, i, slime, danger, cost, growth[:, i] * costs.grows(d), costs)
        seen.append(float(top.mean()))
    risk = -np.expm1(-danger)
    return float((cost + risk * costs.barnacles).mean()), float(risk.mean()), seen


def growth_ahead(ocean: Ocean, ship: Ship) -> np.ndarray:
    mean, root = ocean.joint([(s.port, m) for s, m in zip(ship.stays, months(ship))])
    return np.exp(mean + scenarios(len(ship.stays)) @ root.T)


def price(ocean: Ocean, ship: Ship, doses: list[str], costs: Costs) -> float:
    return follow(ship, [LEVELS.index(d) for d in doses], growth_ahead(ocean, ship), costs)[0]


def plan(ocean: Ocean, ports: list[Port], ship: Ship, costs: Costs) -> Plan:
    n, when = len(ship.stays), months(ship)
    limits = {p.name: LEVELS.index(p.limit) for p in ports}
    caps = [limits[s.port] for s in ship.stays]
    growth = growth_ahead(ocean, ship)

    # One row for each plan so far, one column for each possible ocean.
    code, used, totals = np.zeros(1, int), np.zeros(1, int), np.zeros(1)
    slime, danger, cost = np.full((1, OCEANS), float(ship.slime)), np.zeros((1, OCEANS)), np.zeros((1, OCEANS))
    for i, stay in enumerate(ship.stays):
        parts = []
        for d in range(caps[i] + 1):
            ok = used + UNITS[d] * stay.days <= ship.budget
            if ok.any():
                _, a, b, c = step(ship, i, slime[ok], danger[ok], cost[ok], growth[:, i] * costs.grows(d), costs)
                new = [code[ok] * 4 + d, used[ok] + UNITS[d] * stay.days]
                # After the last stay only the totals are kept: the full tables of the longest voyage would fill the container.
                parts.append([*new, (c - np.expm1(-b) * costs.barnacles).mean(axis=1)] if i == n - 1 else [*new, a, b, c])
        joined = [np.concatenate(x) for x in zip(*parts)]
        if i == n - 1:
            code, used, totals = joined
        else:
            code, used, slime, danger, cost = joined
    order = np.argsort(code)
    code, used, totals = code[order], used[order], totals[order]
    digits = np.array([code // 4 ** (n - 1 - i) % 4 for i in range(n)])
    best = int(np.flatnonzero(totals <= totals.min() + 1e-9)[0])
    doses = [int(x) for x in digits[:, best]]

    total, risk, seen = follow(ship, doses, growth, costs)
    bare, bare_risk, bare_seen = follow(ship, [0] * n, growth, costs)
    same = [(follow(ship, x, growth, costs)[0], d) for d in range(4) for x in [[min(d, c) for c in caps]]
            if sum(UNITS[a] * s.days for a, s in zip(x, ship.stays)) <= ship.budget]
    timer, timer_dose = min(same)

    def forced(i: int, d: int) -> float | None:
        rows = digits[i] == d
        return float(totals[rows].min()) if rows.any() else None

    return Plan(ship.name, total, risk, int(used[best]), ship.budget, timer, LEVELS[timer_dose], bare, bare_risk, [
        StayPlan(s.port, when[i], s.days, s.sea, LEVELS[doses[i]], LEVELS[caps[i]], seen[i], bare_seen[i],
                 {LEVELS[d]: forced(i, d) for d in range(4)}) for i, s in enumerate(ship.stays)])
