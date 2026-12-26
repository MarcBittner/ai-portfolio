"""One answer for one proposal: what the draft is worth, what can be signed instead, and what would raise it."""
import math
from dataclasses import replace

from .promise import THRESHOLDS, Choice, Terms, Verdict, cases_to_prove, counted, half_of, judge, pilot_average, search
from .tables import Case, Kind

STEPS = (10, 25, 50, 100, 200)


class Unknown(ValueError):
    """A design that is not in the log."""


def _percent(x: float) -> int:
    return math.floor(x * 100 + 1e-9)


def _sign(v: Verdict) -> dict | None:
    return None if v.right_floor is None else {"right": _percent(v.right_floor), "alone": _percent(v.alone_floor)}


def _summary(v: Verdict, t: Terms) -> dict:
    return {"right": v.right, "floor": v.right_floor, "alone": v.alone, "miss": v.miss, "saving": v.saving, "credit": v.miss * t.credit,
            "sign": _sign(v), "holds": v.right_floor is not None and v.right_floor >= t.bar}


def _draft(cases: list[Case], kinds: list[Kind], design: str, t: Terms) -> dict:
    mine = [c for c in cases if c.design == design]
    v = judge(cases, kinds, {k.name: Choice(design) for k in kinds}, t)
    right = {k.name: [c.right for c in mine if c.kind == k.name] for k in kinds}
    known = [k for k in kinds if right[k.name] and k.monthly]
    total = sum(k.monthly for k in known)
    return {**_summary(v, t), "design": design, "pilot_right": sum(c.right for c in mine), "cases": len(mine),
            "mix_right": sum(k.monthly * sum(right[k.name]) / len(right[k.name]) for k in known) / total if total else None}


def _any_price(kinds: list[Kind], t: Terms) -> tuple[list[Kind], Terms]:
    """The same proposal with work so dear and mistakes so cheap that a plan is worth its cost: what is left is whether it clears the bar."""
    return [replace(k, minutes=1, wrong_cost=0) for k in kinds], replace(t, person_hour=1e9)


def _single(chosen_on: list[Case], kinds: list[Kind], t: Terms) -> dict[str, Choice] | None:
    """The best contract with one design and one threshold for each kind."""
    best, worth = None, -math.inf
    for design in dict.fromkeys(c.design for c in chosen_on):
        for threshold in THRESHOLDS:
            plan = {k.name: Choice(design, threshold) for k in kinds}
            v = judge(chosen_on, kinds, plan, t)
            if v.right_floor is not None and v.right_floor >= t.bar and v.saving > worth:
                best, worth = plan, v.saving
    return best


def _highest(chosen_on: list[Case], kinds: list[Kind], t: Terms, forced: set[str]) -> float | None:
    """The highest whole per cent for which some plan clears the bar on the choosing half."""
    kinds, t = _any_price(kinds, t)
    low, high = 0, 100
    while high - low > 1:
        middle = (low + high) // 2
        found = search(chosen_on, kinds, replace(t, bar=middle / 100), forced)
        if found and any(c.design for c in found.values()):
            low = middle
        else:
            high = middle
    return low / 100 if low else None


def answer(kinds: list[Kind], cases: list[Case], t: Terms, draft_design: str, forced: set[str], by_hand: dict[str, Choice] | None) -> dict:
    designs = list(dict.fromkeys(c.design for c in cases))
    for d in [draft_design, *(c.design for c in (by_hand or {}).values() if c.design)]:
        if d not in designs:
            raise Unknown(f"{d} is not a design in the pilot log")
    halves = half_of(cases)
    choosing, measuring = ([c for c in cases if halves[c.kind, c.id] == h] for h in (0, 1))
    total = sum(k.monthly for k in kinds)
    pilot = len({(c.kind, c.id) for c in cases})

    plan = {k.name: by_hand.get(k.name, Choice(None)) for k in kinds} if by_hand else search(choosing, kinds, t, forced)
    if plan and not any(c.design for c in plan.values()) and not by_hand:
        plan = None
    highest = None if plan else _highest(choosing, kinds, t, forced)
    single = _single(choosing, kinds, t)
    out: dict = {
        "draft": _draft(cases, kinds, draft_design, t),
        "designs": [{"name": d, "right": pilot_average(cases, d)} for d in designs],
        "kinds": [], "plan": None, "more": [], "months_by_hand": sum(k.monthly * k.minutes * t.person_hour / 60 for k in kinds),
        "single": None if single is None else {**_summary(judge(measuring, kinds, single, t), t), "design": next(iter(single.values())).design,
                                               "threshold": next(iter(single.values())).threshold},
        "highest": highest,
        "unpaid": highest is not None and highest >= t.bar - 1e-9,  # some plan clears the bar, and people still cost the client less
    }
    for k in kinds:
        mine = [c for c in cases if c.kind == k.name]
        n = len({c.id for c in mine})
        drafted = [c.right for c in mine if c.design == draft_design]
        out["kinds"].append({"name": k.name, "monthly": k.monthly, "share": k.monthly / total, "pilot_share": n / pilot, "cases": n,
                             "measured": n // 2, "to_prove": cases_to_prove(t.bar), "draft_right": sum(drafted), "draft_cases": len(drafted)})
    if plan:
        v = judge(measuring, kinds, plan, t)
        rows = []
        for k in kinds:
            c = plan[k.name]
            mine = [x for x in measuring if x.kind == k.name]
            right, wrong, person = counted(mine, c)
            rows.append({"name": k.name, "design": c.design, "threshold": c.threshold, "right": right, "alone": right + wrong,
                         "measured": right + wrong + person, "forced": k.name in forced})
        out["plan"] = {**_summary(v, t), "kinds": rows, "by_hand": bool(by_hand)}
        out["more"] = _more(measuring, kinds, plan, t)
    return out


def _more(measuring: list[Case], kinds: list[Kind], plan: dict[str, Choice], t: Terms) -> list[dict]:
    """What 50 more measured cases of one kind would do to the floor if they turn out like the ones there are."""
    base = judge(measuring, kinds, plan, t)
    if base.right_floor is None:
        return []
    goal = _percent(base.right_floor) + 1
    out = []
    for k in kinds:
        if plan[k.name].design is None or not any(c.kind == k.name and c.design == plan[k.name].design for c in measuring):
            continue
        floors = {n: judge(measuring, kinds, plan, t, {k.name: n}).right_floor for n in STEPS}
        out.append({"name": k.name, "floor": floors[50], "goal": goal, "needed": next((n for n in STEPS if _percent(floors[n]) >= goal), None)})
    return sorted(out, key=lambda m: -m["floor"])
