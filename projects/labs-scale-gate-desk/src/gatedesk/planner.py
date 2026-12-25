"""Gate decisions turned into people and months.

Every bet that may go on is given a set of options (hub, first month, own copies of missing shared
services). An integer program picks at most one option per bet and builds shared services so that no
pool of people is overbooked in any month and the counted benefit of the year is highest.
"""

from __future__ import annotations

import itertools
from collections import defaultdict
from dataclasses import dataclass, field

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import csr_array

from .gates import Judgement, judge, number, run_cost_k
from .models import HUBS, SKILLS, Bet, Hub, People, Portfolio, Service, Skill

MONTHS = 12
LAST_START = 5  # work that cannot start within six months belongs to a later gate
TRIAL_MONTHS = 2
RESTART_MONTHS = 1
SOLVE_SECONDS = 8.0
HIRE_SECONDS = 4.0
GAP = 1e-4
NOISE_K = 2.0  # a difference below this is inside the solver's tolerance
SKILL_NAMES: dict[Skill, str] = {
    "eng": "agent and app engineers", "plat": "platform engineers", "qual": "validation engineers",
}


def people(n: float, skill: Skill) -> str:
    name = SKILL_NAMES[skill]
    return f"{number(n)} {name.removesuffix('s') if n == 1 else name}"


Cell = tuple[Hub, Skill, int]


class NoPlan(ValueError):
    """The promises made cannot be kept with these people."""


@dataclass
class Option:
    bet: str
    hub: Hub
    start: int
    build_from: int | None
    live: int | None
    own: tuple[str, ...]
    waits_for: tuple[str, ...]
    load: dict[Cell, float]
    value_k: float


@dataclass
class ServiceOption:
    id: str
    hub: Hub
    start: int
    live: int
    load: dict[Cell, float]


@dataclass
class Row:
    id: str
    verdict: str
    counted: float
    gate: Judgement
    state: str
    why: str = ""
    hub: Hub | None = None
    start: int | None = None
    build_from: int | None = None
    live: int | None = None
    own_copies: list[str] = field(default_factory=list)
    value_k: float = 0


@dataclass
class Pool:
    hub: Hub
    skill: Skill
    free: float
    used: list[float]


@dataclass
class Plan:
    rows: list[Row]
    services: list[ServiceOption]
    pools: list[Pool]
    value_k: float
    proven: bool


@dataclass
class Hire:
    hub: Hub
    skill: Skill
    gain_k: float
    proven: bool


def _book(load: dict[Cell, float], hub: Hub, people: People, first: int, end: int) -> None:
    for skill, n in people.items():
        for m in range(first, end):
            load[hub, skill, m] += n


def monthly_value_k(bet: Bet, counted: float) -> float:
    return counted * (bet.benefit_k / 12 - run_cost_k(bet))


def _options(bet: Bet, f: Portfolio, gate: Judgement) -> list[Option]:
    if bet.call == "stop" or (gate.verdict == "stop" and bet.call != "now"):
        return []
    # A promise starts the build at once, proof or no proof, and is still counted at what is proven.
    trial = TRIAL_MONTHS if gate.verdict == "continue" and bet.call != "now" else 0
    services = {s.id: s for s in f.services}
    missing = [n for n in bet.needs if not services[n].live]
    hubs = [bet.data] if bet.data != "any" else HUBS
    starts = [0] if bet.call == "now" else range(LAST_START + 1)
    out = []
    for hub, start in itertools.product(hubs, starts):
        for r in range(len(missing) + 1):
            for own in itertools.combinations(missing, r):
                build, run, months = bet.build, bet.run, bet.months
                for n in own:
                    s = services[n]
                    build, run, months = build.plus(s.own_build), run.plus(s.own_run), months + s.own_months
                if hub != bet.hub or start > 0:
                    months += RESTART_MONTHS
                build_from = start + trial
                live = build_from + months
                if live >= MONTHS:
                    continue
                load: dict[Cell, float] = defaultdict(float)
                _book(load, hub, bet.trial, start, build_from)
                _book(load, hub, build, build_from, live)
                _book(load, hub, run, live, MONTHS)
                value = monthly_value_k(bet, gate.counted) * (MONTHS - live)
                waits = tuple(n for n in missing if n not in own)
                out.append(Option(bet.id, hub, start, build_from, live, own, waits, dict(load), value))
    if trial:
        # The cheap way out: prove it first, hold nobody for the build, and ask again at the next gate.
        load = defaultdict(float)
        _book(load, bet.hub, bet.trial, 0, trial)
        out.append(Option(bet.id, bet.hub, 0, None, None, (), (), dict(load), 0.0))
    return out


def options(bet: Bet, f: Portfolio) -> list[Option]:
    return _options(bet, f, judge(bet, f.rules))


def _service_options(s: Service) -> list[ServiceOption]:
    out = []
    for hub, start in itertools.product(HUBS, range(LAST_START + 1)):
        live = start + s.months
        if live >= MONTHS:
            continue
        load: dict[Cell, float] = defaultdict(float)
        _book(load, hub, s.build, start, live)
        _book(load, hub, s.run, live, MONTHS)
        out.append(ServiceOption(s.id, hub, start, live, dict(load)))
    return out


def _solve(f: Portfolio, gates: dict[str, Judgement], extra: tuple[Hub, Skill, int] | None, seconds: float):
    bet_opts = [o for b in f.bets for o in _options(b, f, gates[b.id])]
    wanted = {n for o in bet_opts for n in o.waits_for}
    svc_opts = [o for s in f.services if s.id in wanted for o in _service_options(s)]
    for b in f.bets:
        if b.call == "now" and not any(o.bet == b.id for o in bet_opts):
            raise NoPlan(f"{b.name} cannot be live within the year, even when it starts now.")
    if not bet_opts:
        return [], [], True
    n = len(bet_opts) + len(svc_opts)

    rows: list[dict[int, float]] = []
    low: list[float] = []
    high: list[float] = []

    def add(row: dict[int, float], lo: float, hi: float) -> None:
        rows.append(row)
        low.append(lo)
        high.append(hi)

    by_bet: dict[str, dict[int, float]] = defaultdict(dict)
    for i, o in enumerate(bet_opts):
        by_bet[o.bet][i] = 1
    for b in f.bets:
        if b.id in by_bet:
            add(by_bet[b.id], 1 if b.call == "now" else 0, 1)
    for s in sorted(wanted):
        add({len(bet_opts) + j: 1 for j, o in enumerate(svc_opts) if o.id == s}, 0, 1)

    cells: dict[Cell, dict[int, float]] = defaultdict(dict)
    for i, o in enumerate([*bet_opts, *svc_opts]):
        for cell, k in o.load.items():
            cells[cell][i] = k
    for (hub, skill, m), row in cells.items():
        free = f.free(hub, skill) + (1 if extra and extra[:2] == (hub, skill) and m >= extra[2] else 0)
        add(row, 0, free)

    # A bet wires a shared service in during its last build month, so the service is live before that.
    for b, s in itertools.product(f.bets, sorted(wanted)):
        users = [(i, o) for i, o in enumerate(bet_opts) if o.bet == b.id and s in o.waits_for]
        for m in sorted({o.live for _, o in users}):
            row = {i: 1.0 for i, o in users if o.live <= m}
            row |= {len(bet_opts) + j: -1.0 for j, o in enumerate(svc_opts) if o.id == s and o.live <= m - 1}
            add(row, -np.inf, 0)

    # Small prices settle ties: earlier, in the hub where the squad sits, with fewer copies and builds.
    home = {b.id: b.hub for b in f.bets}
    cost = [-o.value_k + 0.01 * o.start + 0.005 * (o.hub != home[o.bet]) + 0.02 * len(o.own) - 0.5 * (o.live is None)
            for o in bet_opts]
    cost += [0.01 + 0.001 * o.start for o in svc_opts]
    data, ri, ci = zip(*((v, r, c) for r, row in enumerate(rows) for c, v in row.items()))
    a = csr_array((data, (ri, ci)), shape=(len(rows), n))
    res = milp(cost, constraints=LinearConstraint(a, low, high), integrality=np.ones(n), bounds=Bounds(0, 1),
               options={"time_limit": seconds, "mip_rel_gap": GAP})
    if res.x is None:
        raise NoPlan(_why_not(f))
    picked = [i for i, x in enumerate(res.x) if x > 0.5]
    chosen = [bet_opts[i] for i in picked if i < len(bet_opts)]
    built = [svc_opts[i - len(bet_opts)] for i in picked if i >= len(bet_opts)]
    built = [s for s in built if any(s.id in o.waits_for for o in chosen)]
    return chosen, built, res.status == 0


def _why_not(f: Portfolio) -> str:
    promised = [b for b in f.bets if b.call == "now"]
    for b in promised:
        for skill, need in b.build.items():
            if all(need > f.free(h, skill) for h in (HUBS if b.data == "any" else [b.data])):
                return (f"{b.name} cannot start now: its build needs {people(need, skill)} in {b.hub} "
                        f"and {number(f.free(b.hub, skill))} are free there.")
    names = " and ".join(b.name for b in promised)
    if len(promised) == 1:
        return f"{names} cannot start now. In a later month its build needs more people than are free."
    return f"{names} cannot all start now. Together they need more people than are free."


def _used(items) -> dict[Cell, float]:
    total: dict[Cell, float] = defaultdict(float)
    for o in items:
        for cell, k in o.load.items():
            total[cell] += k
    return total


def _who(ids_loads: list[tuple[str, dict[Cell, float]]], cell: Cell) -> str:
    names = [f"{name} ({number(load[cell])})" for name, load in ids_loads if load.get(cell)]
    return ", ".join(names) if names else "live products"


def _blocked(bet: Bet, gate: Judgement, f: Portfolio, others, hub: Hub) -> str:
    """Why the bet does not start in the first month: the scarcest pool that has no room, and who is in it."""
    tries = [o for o in _options(bet, f, gate) if o.hub == hub and o.start == 0 and o.live is not None]
    if not tries:
        return "It cannot be live within the year."
    tries.sort(key=lambda o: (len(o.own), o.live))
    names = {b.id: b.name for b in f.bets} | {s.id: s.name for s in f.services}
    total = _used(o for _, o in others)
    ids_loads = [(names[i], o.load) for i, o in others]
    worst: tuple[float, Cell, float] | None = None
    for cell, need in tries[0].load.items():
        lack = total.get(cell, 0) + need - f.free(cell[0], cell[1])
        if lack > 1e-6 and (worst is None or lack > worst[0] + 1e-9 or (lack > worst[0] - 1e-9 and cell[2] < worst[1][2])):
            worst = (lack, cell, need)
    if worst:
        _, cell, need = worst
        room = max(0.0, f.free(cell[0], cell[1]) - total.get(cell, 0))
        return (f"In month {cell[2] + 1} it would need {people(need, cell[1])} in {cell[0]}, with "
                f"{number(room)} of {number(f.free(cell[0], cell[1]))} free. Taken by: {_who(ids_loads, cell)}.")
    if tries[0].waits_for:
        return "It waits for " + " and ".join(names[n] for n in tries[0].waits_for) + ", which is cheaper than its own copy."
    return "Another order of work brings more in the year."


def plan(f: Portfolio, extra: tuple[Hub, Skill, int] | None = None, seconds: float = SOLVE_SECONDS) -> Plan:
    gates = {b.id: judge(b, f.rules) for b in f.bets}
    chosen, built, proven = _solve(f, gates, extra, seconds)
    at = {o.bet: o for o in chosen}
    rows = []
    for b in f.bets:
        gate, o = gates[b.id], at.get(b.id)
        row = Row(b.id, gate.verdict, gate.counted, gate, "stopped")
        rows.append(row)
        if b.call == "stop":
            row.why = "Stopped by you."
        elif o:
            row.state = "trial" if o.live is None else "now" if o.start == 0 else "later"
            row.hub, row.start, row.build_from, row.live = o.hub, o.start, o.build_from, o.live
            row.own_copies, row.value_k = list(o.own), o.value_k
        elif gate.verdict != "stop":
            row.state = "parked"
        if row.state in ("later", "parked", "trial"):
            others = [(x.bet, x) for x in chosen if x.bet != b.id] + [(s.id, s) for s in built]
            row.why = _blocked(b, gate, f, others, row.hub or b.hub)
    used = _used([*chosen, *built])
    pools = [
        Pool(h, s, f.free(h, s), [round(used.get((h, s, m), 0), 3) for m in range(MONTHS)]) for h in HUBS for s in SKILLS
    ]
    return Plan(rows, built, pools, sum(o.value_k for o in chosen), proven)


@dataclass
class EvenRow:
    id: str
    live: int | None
    value_k: float


@dataclass
class Even:
    rows: list[EvenRow]
    value_k: float
    asked: dict[Skill, float]
    free: dict[Skill, float]


def even_share(f: Portfolio) -> Even:
    """What happens when every lead gets a yes: all start now, copy what is missing, and share each pool evenly."""
    services = {s.id: s for s in f.services}
    left, build, run, live = {}, {}, {}, {}
    for b in f.bets:
        build[b.id], run[b.id], left[b.id] = b.build, b.run, float(b.months)
        for s in (services[n] for n in b.needs):
            if not s.live:
                build[b.id] = build[b.id].plus(s.own_build)
                run[b.id] = run[b.id].plus(s.own_run)
                left[b.id] += s.own_months
    asked: dict[Skill, float] = {s: sum(getattr(build[b.id], s) for b in f.bets) for s in SKILLS}
    for m in range(MONTHS):
        load: dict[tuple[Hub, Skill], float] = defaultdict(float)
        busy: dict[tuple[Hub, Skill], float] = defaultdict(float)
        for b in f.bets:
            for skill, n in (run if b.id in live else build)[b.id].items():
                (busy if b.id in live else load)[b.hub, skill] += n
        speed = {p: min(1.0, max(0.0, f.free(*p) - busy[p]) / n) for p, n in load.items()}
        for b in f.bets:
            if b.id in live:
                continue
            left[b.id] -= min([1.0, *(speed[b.hub, s] for s, _ in build[b.id].items())])
        for b in f.bets:
            if b.id not in live and left[b.id] <= 1e-9 and m + 1 < MONTHS:
                live[b.id] = m + 1
    rows = []
    for b in f.bets:
        at = live.get(b.id)
        gain = monthly_value_k(b, judge(b, f.rules).counted) * (MONTHS - at) if at is not None else 0.0
        rows.append(EvenRow(b.id, at, gain))
    free = {s: sum(f.free(h, s) for h in HUBS) for s in SKILLS}
    return Even(rows, sum(r.value_k for r in rows), asked, free)


def changes(before: Plan, after: Plan) -> list[str]:
    """Bets whose place in the plan is not the same, as ids."""
    old = {r.id: (r.state, r.hub, r.start, r.live) for r in before.rows}
    return [r.id for r in after.rows if old.get(r.id) != (r.state, r.hub, r.start, r.live)]


def hire(f: Portfolio, before: float, hub: Hub, skill: Skill) -> Hire:
    """One more person in one pool from the hire month on, against a year that brings `before` without them."""
    p = plan(f, (hub, skill, f.hire_month), HIRE_SECONDS)
    gain = p.value_k - before
    return Hire(hub, skill, gain if gain > NOISE_K else 0.0, p.proven)
