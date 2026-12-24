"""Works through every combination of answers and says in how many of them the bid holds.

A case holds when the design is allowed, the last task ends by the deadline, and the people cost no more than the
price less the least margin. People are paid from their first task to their last, waiting included, because a
consultant between two tasks of one project cannot be sold to another.
"""
import math
from dataclasses import dataclass, field, replace
from itertools import combinations, product

from .bid import CLIENT, Bid, BidError

WEEK = 5
SECOND_PERSON = 0.8
SAFE = 0.8
MAY_BREAK = 0.3
SURE = 0.9


@dataclass(frozen=True)
class Plan:
    design: str
    people: tuple[tuple[str, int], ...]
    cut: tuple[str, ...]
    price: float
    deadline_weeks: float
    known: tuple[tuple[str, int], ...] = ()
    chances: tuple[tuple[str, tuple[float, ...]], ...] = ()

    @staticmethod
    def of(bid: Bid, design: str | None = None, people: dict | None = None, cut=(), price: float | None = None,
           deadline_weeks: float | None = None, known: dict | None = None, chances: dict | None = None) -> "Plan":
        problems = []
        if design is not None and design not in bid.designs:
            problems.append(f"No design called {design}")
        for r, n in (people or {}).items():
            if r not in bid.roles:
                problems.append(f"No role called {r}")
            elif not 1 <= n <= 9:
                problems.append(f"{bid.roles[r].label}: use 1 to 9 people")
        for t in cut:
            if t not in bid.tasks:
                problems.append(f"No task called {t}")
            elif not bid.tasks[t].optional:
                problems.append(f"{bid.tasks[t].label} is not optional")
        for f, i in (known or {}).items():
            if f not in bid.facts or not 0 <= i < len(bid.facts[f].answers):
                problems.append(f"No answer {i} for {f}")
        for f, c in (chances or {}).items():
            if f not in bid.facts or len(c) != len(bid.facts[f].answers):
                problems.append(f"The chances for {f} do not match its answers")
            elif sum(c) <= 0 or min(c) < 0:
                problems.append(f"{bid.facts[f].label}: at least one answer needs a chance above 0")
        if problems:
            raise BidError(problems)
        return Plan(design or next(iter(bid.designs)),
                    tuple((r, (people or {}).get(r, role.people)) for r, role in bid.roles.items()),
                    tuple(sorted(set(cut))), price or bid.price, deadline_weeks or bid.deadline_weeks,
                    tuple(sorted((known or {}).items())), tuple((f, tuple(c)) for f, c in (chances or {}).items()))


@dataclass
class Outcome:
    answers: tuple[int, ...]
    possible: bool
    weeks: float
    cost: float
    waiting: dict[str, float]
    spans: dict[str, tuple[float, float]]


@dataclass
class Weighed:
    holds: float
    on_time: float
    on_budget: float
    possible: float
    overrun: float  # average over the cases that cost too much
    cases: int
    rows: list[tuple[float, Outcome, bool]] = field(repr=False, default_factory=list)


def _work(bid: Bid, plan: Plan) -> list[tuple[str, float, list[tuple[int, list[float]]]]]:
    """Each kept task with its days for this team and design, and the factors its facts put on them."""
    people, at = dict(plan.people), {f: i for i, f in enumerate(bid.facts)}
    out = []
    for name, t in bid.tasks.items():
        if name in plan.cut:
            continue
        days = t.days_in.get(plan.design, t.days)
        if t.role != CLIENT:
            days *= (1 + bid.reserve / 100) / (1 + SECOND_PERSON * (people[t.role] - 1))
        out.append((name, days, [(at[f], factors) for f, factors in t.by.items()]))
    return out


def _after(bid: Bid, cut: tuple[str, ...]) -> dict[str, set[str]]:
    """What each kept task waits on; a cut task passes on what it was waiting for itself."""
    def real(name: str) -> set[str]:
        return set().union(*(real(a) if a in cut else {a} for a in bid.tasks[name].after)) if bid.tasks[name].after \
            else set()
    return {n: real(n) for n in bid.tasks if n not in cut}


def schedule(bid: Bid, days: dict[str, float], after: dict[str, set[str]]) -> dict[str, tuple[float, float]]:
    """Each role works on one task at a time and takes the first one in the file that is ready.

    Client tasks run side by side.
    """
    spans: dict[str, tuple[float, float]] = {}
    free: dict[str, float] = {}
    left = [(name, bid.tasks[name].role, after[name]) for name in days]
    now = 0.0
    while left:
        waits, soon = [], math.inf
        for name, role, before in left:
            ready = free.get(role, 0.0)
            for a in before:
                # A task that has not started has no end yet; one of those that run will wake it.
                ready = max(ready, spans[a][1] if a in spans else math.inf)
            if ready <= now:
                end = now + days[name]
                spans[name] = (now, end)
                if role != CLIENT:
                    free[role] = end
                soon = min(soon, end)
            else:
                waits.append((name, role, before))
                soon = min(soon, ready)
        now, left = soon, waits
    return spans


def _price_up(bid: Bid, plan: Plan, spans: dict[str, tuple[float, float]]) -> tuple[float, float, dict[str, float]]:
    end = max((e for _, e in spans.values()), default=0.0)
    cost, waiting = 0.0, {}
    for role, n in plan.people:
        mine = [s for t, s in spans.items() if bid.tasks[t].role == role and s[1] > s[0]]
        if bid.roles[role].whole_project:
            paid = end
        elif mine:
            paid = max(e for _, e in mine) - min(s for s, _ in mine)
            idle = paid - sum(e - s for s, e in mine)
            if idle > 1e-9:
                waiting[role] = round(idle * n, 6)
        else:
            paid = 0.0
        cost += paid * n * bid.roles[role].day_cost
    return end, cost, waiting


def outcomes(bid: Bid, plan: Plan) -> list[Outcome]:
    known = dict(plan.known)
    ranges = [[known[f]] if f in known else range(len(x.answers)) for f, x in bid.facts.items()]
    after, work = _after(bid, plan.cut), _work(bid, plan)
    bars = {f: set(bad) for f, bad in bid.designs[plan.design].not_if.items()}
    done: dict[tuple[float, ...], tuple] = {}
    out = []
    for answers in product(*ranges):
        days = {n: math.prod([d, *(f[answers[at]] for at, f in by)]) for n, d, by in work}
        key = tuple(days.values())
        if key not in done:
            spans = schedule(bid, days, after)
            done[key] = (*_price_up(bid, plan, spans), spans)
        end, cost, waiting, spans = done[key]
        possible = not any(a in bars.get(f, ()) for f, a in zip(bid.facts, answers, strict=True))
        out.append(Outcome(answers, possible, end / WEEK, cost, waiting, spans))
    return out


def shares(bid: Bid, plan: Plan) -> dict[str, list[float]]:
    own, known = dict(plan.chances), dict(plan.known)
    out = {}
    for f, x in bid.facts.items():
        c = own.get(f) or [a.chance for a in x.answers]
        out[f] = [float(i == known[f]) for i in range(len(c))] if f in known else [v / sum(c) for v in c]
    return out


def _fits(o: Outcome, bid: Bid, plan: Plan) -> tuple[bool, bool]:
    return o.weeks <= plan.deadline_weeks + 1e-9, o.cost <= plan.price * (1 - bid.least_margin / 100) + 1e-6


def weigh(bid: Bid, plan: Plan, cases: list[Outcome] | None = None) -> Weighed:
    share = list(shares(bid, plan).values())
    w = Weighed(0, 0, 0, 0, 0, 0)
    for o in cases if cases is not None else outcomes(bid, plan):
        p = math.prod(s[a] for s, a in zip(share, o.answers, strict=True))
        if p <= 0:
            continue
        time, budget = _fits(o, bid, plan)
        ok = o.possible and time and budget
        w.cases += 1
        w.holds += p * ok
        w.on_time += p * time
        w.on_budget += p * budget
        w.possible += p * o.possible
        w.overrun += p * max(0.0, o.cost - plan.price * (1 - bid.least_margin / 100))
        w.rows.append((p, o, ok))
    over = sum(p for p, o, _ in w.rows if not _fits(o, bid, plan)[1])
    w.overrun = w.overrun / over if over else 0.0
    for k in ("holds", "on_time", "on_budget", "possible"):
        setattr(w, k, min(1.0, round(getattr(w, k), 12)))
    return w


def _given(w: Weighed, at: int, answer: int) -> float:
    mine = [(p, ok) for p, o, ok in w.rows if o.answers[at] == answer]
    total = sum(p for p, _ in mine)
    return sum(p for p, ok in mine if ok) / total if total else 0.0


def questions(bid: Bid, plan: Plan, w: Weighed | None = None) -> list[dict]:
    """Open facts, the one whose answer moves the odds furthest first."""
    w = w or weigh(bid, plan)
    known, share = dict(plan.known), shares(bid, plan)
    out = []
    for at, f in enumerate(bid.facts):
        if f in known:
            continue
        given = [_given(w, at, i) if s else None for i, s in enumerate(share[f])]
        swing = math.sqrt(sum(s * (g - w.holds) ** 2 for s, g in zip(share[f], given, strict=True) if g is not None))
        out.append({"fact": f, "swing": round(swing, 12), "answers": [
            {"chance": s, "holds": None if g is None else round(g, 12)} for s, g in zip(share[f], given, strict=True)]})
    return sorted(out, key=lambda q: -q["swing"])


def _within(w: Weighed, allowed: dict[int, set[int]]) -> tuple[float, float]:
    """Share of cases inside the limits, and how often the bid holds there."""
    mine = [(p, ok) for p, o, ok in w.rows if all(o.answers[at] in good for at, good in allowed.items())]
    inside = sum(p for p, _ in mine)
    return inside, (sum(p for p, ok in mine if ok) / inside if inside else 0.0)


def limits(bid: Bid, plan: Plan, w: Weighed) -> tuple[list[dict], float, float] | None:
    """Answers to exclude in the contract so that the bid holds in 80% of what remains.

    Tries every set of up to three answers and keeps the one least likely to be broken. A limit the client is
    likely to break is an argument later, not a protection.
    """
    share, known = shares(bid, plan), dict(plan.known)
    facts = list(bid.facts)
    full = {at: {i for i, s in enumerate(share[f]) if s} for at, f in enumerate(facts) if f not in known}
    options = [(at, i) for at, good in full.items() if len(good) > 1 for i in good]
    best = None
    for size in (1, 2, 3) if len(w.rows) <= 400 else (1, 2):
        for drop in combinations(options, size):
            allowed = {at: full[at] - {i for a, i in drop if a == at} for at in {a for a, _ in drop}}
            if not all(allowed.values()):
                continue
            inside, holds = _within(w, allowed)
            if holds >= SAFE - 1e-9 and (best is None or (inside, holds) > (best[0] + 1e-9, best[1])):
                best = inside, holds, allowed
    if best is None:
        return None
    inside, holds, allowed = best
    rows = [{"fact": facts[at], "allowed": sorted(good)} for at, good in sorted(allowed.items())]
    return rows, round(1 - inside, 12), round(holds, 12)


def discovery(bid: Bid, plan: Plan, w: Weighed) -> dict:
    """The questions to pay for first: added one by one until we would know, 9 times in 10, whether the bid holds."""
    facts, chosen = list(bid.facts), []

    def sure(names: list[str]) -> float:
        groups: dict[tuple, list[float]] = {}
        for p, o, ok in w.rows:
            g = groups.setdefault(tuple(o.answers[facts.index(f)] for f in names), [0.0, 0.0])
            g[ok] += p
        return sum(max(g) for g in groups.values())

    open_facts = [q["fact"] for q in questions(bid, plan, w) if q["swing"] > 1e-9]
    while open_facts and sure(chosen) < SURE:
        best = max(open_facts, key=lambda f: sure([*chosen, f]))
        chosen.append(best)
        open_facts.remove(best)
    days = sum(bid.facts[f].ask_days for f in chosen)
    dearest = max(r.day_cost for r in bid.roles.values())
    order = [q["fact"] for q in questions(bid, plan, w)]
    return {"facts": sorted(chosen, key=order.index), "days": days, "sure": round(min(1.0, sure(chosen)), 12), "cost": days * dearest}


def advise(bid: Bid, plan: Plan, w: Weighed | None = None) -> dict:
    w = w or weigh(bid, plan)
    out = {"holds": w.holds, "limits": [], "limits_broken": 0.0, "holds_with_limits": w.holds, "discovery": None}
    if w.holds >= SAFE:
        return out | {"verdict": "fixed"}
    found = limits(bid, plan, w)
    if found:
        rows, broken, holds = found
        out |= {"limits": rows, "limits_broken": broken, "holds_with_limits": holds}
        if broken <= MAY_BREAK + 1e-9:
            return out | {"verdict": "limits"}
    if w.holds == 0:
        return out | {"verdict": "decline"}
    return out | {"verdict": "discovery", "discovery": discovery(bid, plan, w)}


def _enough(rows: list[tuple[float, float]]) -> float | None:
    """Smallest value that covers 80% of all cases, from (weight, value needed) pairs."""
    total = 0.0
    for p, value in sorted(rows, key=lambda r: r[1]):
        total += p
        if total >= SAFE - 1e-9:
            return value
    return None


def levers(bid: Bid, plan: Plan, w: Weighed | None = None) -> list[dict]:
    """Every single change we could make, each one worked through all cases again."""
    w = w or weigh(bid, plan)
    people = dict(plan.people)
    tries = [("design", d, None, replace(plan, design=d)) for d in bid.designs if d != plan.design]
    for r, n in people.items():
        for kind, to in (("add", n + 1), ("remove", n - 1)):
            if bid.roles[r].whole_project:
                continue
            if 1 <= to <= 9:
                tries.append((kind, r, to, replace(plan, people=tuple((people | {r: to}).items()))))
    for t, task in bid.tasks.items():
        if task.optional and t not in plan.cut:
            tries.append(("cut", t, None, replace(plan, cut=tuple(sorted((*plan.cut, t))))))
    margin = 1 - bid.least_margin / 100
    price = _enough([(p, o.cost / margin) for p, o, _ in w.rows if o.possible and _fits(o, bid, plan)[0]])
    if price and price > plan.price:
        to = math.ceil(price / 1000 - 1e-9) * 1000
        tries.append(("price", "", to, replace(plan, price=to)))
    weeks = _enough([(p, o.weeks) for p, o, _ in w.rows if o.possible and _fits(o, bid, plan)[1]])
    if weeks and weeks > plan.deadline_weeks:
        to = math.ceil(weeks - 1e-9)
        tries.append(("deadline", "", to, replace(plan, deadline_weeks=to)))
    before = _middle(w)
    out = []
    for kind, target, value, p in tries:
        x = weigh(bid, p)
        after = _middle(x)
        out.append({"kind": kind, "target": target, "value": value, "holds": x.holds, "gain": x.holds - w.holds,
                    "cost": after[0] - before[0], "weeks": after[1] - before[1], "possible": x.possible})
    return sorted(out, key=lambda x: (-round(x["holds"], 6), x["cost"]))


def _middle(w: Weighed) -> tuple[float, float]:
    """Average cost and weeks over all cases."""
    return sum(p * o.cost for p, o, _ in w.rows), sum(p * o.weeks for p, o, _ in w.rows)
