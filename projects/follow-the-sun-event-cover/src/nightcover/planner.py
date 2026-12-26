"""Chooses the shift moves: the least risk the budget and the working rules allow, then the lowest cost.
Once people were told a plan, each further change must also be worth calling somebody for."""
from collections import defaultdict

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import csr_matrix

from .model import InputError, Move, Person, Scenario
from .rules import LATE, Week, breaks, rest_hours

KILO = 1000.0  # people-hours are solved in thousands to keep the numbers near one
# Risk is solved to the end. The price of an equally safe plan may be up to 1% above the lowest.
RISK_SEARCH = {"time_limit": 10, "mip_rel_gap": 1e-6}
PRICE_SEARCH = {"time_limit": 5, "node_limit": 60, "mip_rel_gap": 1e-2}


class _Model:
    def __init__(self):
        self.cost, self.upper, self.whole = [], [], []
        self.rows, self.low, self.high = [], [], []

    def var(self, cost=0.0, whole=False) -> int:
        self.cost.append(cost)
        self.upper.append(1.0)
        self.whole.append(int(whole))
        return len(self.cost) - 1

    def add(self, terms: dict[int, float], low=-np.inf, high=np.inf) -> None:
        self.rows.append(terms)
        self.low.append(low)
        self.high.append(high)

    def solve(self, cost, search):
        r, c, v = [], [], []
        for i, terms in enumerate(self.rows):
            for j, x in terms.items():
                r.append(i)
                c.append(j)
                v.append(x)
        a = csr_matrix((v, (r, c)), shape=(len(self.rows), len(self.cost)))
        return milp(np.array(cost), integrality=np.array(self.whole), bounds=Bounds(0, np.array(self.upper)),
                    constraints=LinearConstraint(a, self.low, self.high),
                    options=search)


def locked_days(s: Scenario, city: str) -> int:
    """Days before this one are over when the absence is reported. London has worked the day itself."""
    if not s.absences:
        return 0
    return s.absences[-1].day + (city == "London")


def plan(s: Scenario, adopted: list[Move] | None = None, extra_shifts: int = 1) -> dict:
    w = Week(s)
    keep = w.names(adopted) if adopted is not None else None
    before = w.evaluate(adopted or [])
    m = _Model()
    money, changes = {}, {}
    active = defaultdict(set)  # slot -> choice variables that put a person on shift
    on_call = defaultdict(set)
    who: dict[int, Person] = {}
    choice: dict[tuple[str, int], dict[str | None, int]] = {}

    for p in s.people:
        for day in range(-1, 8):
            options = [None, *w.options(p, day)]
            fixed = None
            if keep is not None and 0 <= day < locked_days(s, p.city) and (p.id, day) not in w.away:
                fixed = keep.get((p.id, day))
                options = [fixed]
            elif keep is not None and (p.id, day) in keep and keep[p.id, day] not in options \
                    and (p.id, day) not in w.away:
                raise InputError(f"The adopted plan has a shift for {p.id} that the roster no longer allows. "
                                 "Reset the plan first")
            mine = {}
            for name in options:
                x = m.var(whole=True)
                mine[name] = x
                who[x] = p
                money[x] = w.price(p, day, name)
                told = keep.get((p.id, day)) if keep is not None else None
                changes[x] = float(name != told and (p.id, day) not in w.away)
                for t in w.slots(p, day, name):
                    active[t].add(x)
                for t in w.call_slots(p, day, name):
                    on_call[t].add(x)
            m.add(dict.fromkeys(mine.values(), 1.0), 1, 1)
            choice[p.id, day] = mine

        for day in range(-1, 7):
            for a, x in choice[p.id, day].items():
                for b, y in choice[p.id, day + 1].items():
                    if a is None and b is None:
                        continue
                    rest = rest_hours(w, p, day, a, b)
                    if rest is not None and rest < s.settings.min_rest:
                        m.add({x: 1, y: 1}, high=1)
        week = [(d, n, x) for d in range(7) if (p.id, d) not in w.away for n, x in choice[p.id, d].items() if n]
        late = {x: 1.0 for d, n, x in week if n in LATE}
        extra = {x: 1.0 for d, n, x in week if d not in p.days}
        if late:
            m.add(late, high=s.settings.max_late_nights)
        if extra:
            m.add(extra, high=extra_shifts)
    m.add({x: c for x, c in money.items() if c}, high=s.settings.budget)
    _cover(w, m, active, on_call, who)

    risk = np.array(m.cost)
    if keep is not None:
        for x, changed in changes.items():
            risk[x] = changed * s.settings.change_worth / KILO
    first = m.solve(risk, RISK_SEARCH)
    if first.x is None:
        raise InputError("No plan was found for this input in the time allowed. Try fewer people or events")
    m.add({i: c for i, c in enumerate(risk) if c}, high=float(first.fun) + 1e-4)
    then = np.zeros(len(m.cost))
    for x, dollars in money.items():
        then[x] = dollars + changes[x] * 2
    second = m.solve(then / 100, PRICE_SEARCH)
    best = second if second.x is not None else first

    moves = [Move(person=pid, day=day, shift=name) for (pid, day), mine in choice.items()
             for name, x in mine.items() if name and 0 <= day <= 6 and best.x[x] > 0.5 and (pid, day) not in w.away]
    moves = _prune(w, moves, keep)
    out = {"moves": moves, "before": before, "result": w.evaluate(moves),
           "proven": first.status == 0}
    if keep is not None:
        now = w.names(moves)
        out["changes"] = [{"person": pid, "day": day, "was": keep.get((pid, day)), "now": now.get((pid, day))}
                          for pid, day in sorted(keep.keys() | now.keys(), key=lambda k: (k[1], k[0]))
                          if keep.get((pid, day)) != now.get((pid, day)) and (pid, day) not in w.away]
    return out


def _prune(w: Week, moves: list[Move], keep: dict | None) -> list[Move]:
    """Undo each change that buys nothing. The price search may leave some behind."""
    told = keep or {}
    risk = w.evaluate(moves)["at_risk"]
    names = w.names(moves)

    def as_moves(n):
        return sorted((Move(person=p, day=d, shift=x) for (p, d), x in n.items()), key=lambda v: (v.day, v.person))

    undone = True
    while undone:
        undone = False
        for key in sorted(names.keys() | told.keys()):
            if names.get(key) == told.get(key) or key in w.away:
                continue
            back = {k: v for k, v in names.items() if k != key} | ({key: told[key]} if key in told else {})
            if breaks(w, as_moves(back)):
                continue
            r = w.evaluate(as_moves(back))
            if r["at_risk"] <= risk + 1e-6 and r["cost"] <= w.s.settings.budget:
                names, undone = back, True
    return as_moves(names)


def _cover(w: Week, m: _Model, active: dict, on_call: dict, who: dict[int, Person]) -> None:
    """Empty seats and cold handovers, over stretches of time in which nothing changes."""
    stretches: list[list] = []
    for t in range(w.n):
        key = (tuple(w.seats[t]), frozenset(active[t]), frozenset(on_call[t]))
        if stretches and stretches[-1][0] == key:
            stretches[-1][2] += 1
        else:
            stretches.append([key, t, 1])
    nobody = None
    desk_before: set[int] = set()
    for (seats, on, call), _, length in stretches:
        groups = defaultdict(list)
        for seat in seats:
            city = w.s.events[seat.event].city if seat.event is not None else None
            groups["desk" if "desk" in seat.role else seat.role, city].append(seat)
        desk = {x for x in on if who[x].team == "desk"}
        for (role, city), wanted in groups.items():
            fill = desk if role == "desk" else {
                x for x in on if who[x].team == role and city in (None, who[x].city)}
            if role == "lead":
                fill = fill | set(call)
            empty = [m.var(seat.people * length / 2 / KILO) for seat in wanted]
            m.add({**dict.fromkeys(empty, 1.0), **dict.fromkeys(fill, 1.0)}, low=len(wanted))
            if role == "desk":
                for x in desk:  # the seat is empty only when truly nobody is there
                    m.add({empty[0]: 1, x: 1}, high=1)
                if nobody is not None:
                    cold = m.var(wanted[0].people / 2 / KILO)
                    terms = {cold: 1.0, nobody: 1.0, empty[0]: 1.0}
                    terms.update(dict.fromkeys(desk & desk_before, 1.0))
                    m.add(terms, low=1)
                nobody = empty[0]
        desk_before = desk


def reasons(s: Scenario, moves: list[Move]) -> list[dict]:
    """Take each move away again and look at what goes wrong without it."""
    w = Week(s)

    def seats(some):
        here, call = w.on_shift(some)
        return w.empty_seats(here, call)

    with_plan, now = seats(moves), w.evaluate(moves)["at_risk"]
    out = []
    for mv in moves:
        without = [x for x in moves if x is not mv]
        row = {**mv.model_dump(), "cost": w.price(w.people[mv.person], mv.day, mv.shift)}
        broken = breaks(w, without)
        if broken and mv.shift != "rest" and mv.day in w.people[mv.person].days:
            # Going back would break the rest rule, so the honest comparison is a day at home.
            without = [x if x is not mv else mv.model_copy(update={"shift": "rest"}) for x in moves]
        elif broken:
            out.append({**row, "kind": "rest", "why": broken[0], "people_hours": 0.0, "opens": []})
            continue
        more = w.evaluate(without)["at_risk"] - now
        opens = w.runs({k: v for k, v in seats(without).items() if k not in with_plan})
        out.append({**row, "kind": "cover" if more > 1e-6 else "rest" if broken else "kept",
                    "why": broken[0] if broken else "", "people_hours": more,
                    "opens": opens})
    return out


def given_up(s: Scenario, moves: list[Move]) -> list[dict]:
    """Seats the roster fills today and the plan leaves empty."""
    w = Week(s)
    base, new = (w.empty_seats(*w.on_shift(x)) for x in ([], moves))
    return w.runs({k: v for k, v in new.items() if k not in base})


def closers(s: Scenario, moves: list[Move], adopted: list[Move] | None = None) -> list[dict]:
    """What would close the rest: more money, a looser rule, or one more person. Each is planned anew."""
    now = Week(s).evaluate(moves)
    out = [{"key": "now", "at_risk": now["at_risk"], "cost": now["cost"],
            "covered": sum(e["covered"] for e in now["events"])}]

    def attempt(key, change):
        t = s.model_copy(deep=True)
        change(t)
        p = plan(t, adopted=adopted, extra_shifts=1)
        row = {"key": key, "at_risk": p["result"]["at_risk"], "cost": p["result"]["cost"],
               "covered": sum(e["covered"] for e in p["result"]["events"]), "proven": p["proven"]}
        out.append(row)

    def no_limit(t):
        t.settings.budget = 1_000_000

    def more_nights(t):
        t.settings.max_late_nights = min(7, t.settings.max_late_nights + 1)

    attempt("money", no_limit)
    attempt("nights", more_nights)
    short = {}
    for g in now["gaps"]:
        team = "desk" if "desk" in g["role"] else g["role"]
        short.setdefault((team, g["city"] or "Los Angeles"), 0)
        short[team, g["city"] or "Los Angeles"] += g["people_hours"]
    for team, city in sorted(short, key=lambda k: -short[k])[:3]:
        start, end = ("16:00", "01:00") if city == "Los Angeles" else ("14:00", "23:00")
        new = Person(id=f"one more {team}", team=team, city=city, days=[1, 2, 3, 4, 5],
                     start=start, end=end, rate=0, movable=False)
        attempt(f"hire-{team}-{city}", lambda t, n=new: t.people.append(n))
        rates = [p.rate for p in s.people if (p.team, p.city) == (team, city)]
        out[-1]["pay"] = 5 * 9 * sum(rates) / len(rates) if rates else None
    return out
