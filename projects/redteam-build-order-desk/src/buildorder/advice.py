"""Turns runs of the model into advice. Every reason is a second run with one thing changed, not a rule of thumb."""
import math
import threading
from functools import lru_cache

from . import engine
from .model import STAGES, Plan
from .trust import extra_cases, upper_bound

STEP = {"attack": "Write attacks", "run": "Run in sandbox", "grade": "Grade severity", "write": "Reproduce and report"}


@lru_cache(maxsize=64)
def _search(plan_json: str) -> engine.Found:
    return engine.search(Plan.model_validate_json(plan_json))


_one_search = threading.Lock()  # visitors share half a processor: searches queue, everything else goes on


def search(plan: Plan) -> engine.Found:
    with _one_search:
        return _search(plan.model_dump_json())


def _names(plan: Plan, ids) -> list[str]:
    return [e.name for e in plan.engagements if e.id in ids]


def _by_date(plan: Plan, r: engine.Run) -> float:
    return sum(engine.by_due(plan, r).values())


def _compare(plan: Plan, now: engine.Run, then: engine.Run) -> tuple[list[str], list[str], int]:
    """Reports gained, reports lost and extra scenarios by their dates, going from `now` to `then`."""
    a, b = now.kept(), then.kept()
    return _names(plan, b - a), _names(plan, a - b), round(_by_date(plan, then) - _by_date(plan, now))


def _with_needs(plan: Plan, bid: str) -> list[str]:
    needs = next(b.needs for b in plan.builds if b.id == bid)
    out: list[str] = []
    for n in needs:
        out += [x for x in _with_needs(plan, n) if x not in out]
    return [*out, bid]


def _why(plan: Plan, order: list[str], bid: str, now: engine.Run) -> str:
    gained, lost, more = _compare(plan, now, engine.run(plan, [i for i in order if i != bid]))
    if lost and gained:
        return f"Without it you lose {', '.join(lost)} but keep {', '.join(gained)}."
    if lost:
        return f"Without it you lose {', '.join(lost)}."
    if gained:
        return f"Take it out and you keep {', '.join(gained)}."
    if more < 0:
        return f"Without it {-more} fewer scenarios are done by their dates."
    if more > 0:
        return f"Take it out and {more} more scenarios are done by their dates."
    return "Taking it out changes no report."


def _put_first(plan: Plan, order: list[str], bid: str) -> list[str]:
    first = _with_needs(plan, bid)
    return [*first, *(i for i in order if i not in first)]


def _hold(plan: Plan, order: list[str], bid: str, now: engine.Run) -> str:
    b = next(b for b in plan.builds if b.id == bid)
    if b.evidence and extra_cases(b.evidence.severe_checked, b.evidence.missed, b.evidence.bar) is None:
        return ("At this miss rate no practical number of double reads clears the bar, so it never saves a reviewer hour. "
                "Improve the grader before you schedule it.")
    gained, lost, more = _compare(plan, now, engine.run(plan, _put_first(plan, order, bid)))
    if gained and lost:
        return f"Started first, it keeps {', '.join(gained)} but loses {', '.join(lost)}."
    if lost:
        return f"Started first, it loses {', '.join(lost)}."
    if gained:
        return f"Started first, it keeps {', '.join(gained)}."
    if more:
        return (f"Started first, it saves no report: {abs(more)} {'more' if more > 0 else 'fewer'} scenarios "
                "are done by their dates.")
    return "Started first, it changes no report and no count: other steps set the pace."


def _effect(plan: Plan, bid: str) -> str:
    b = next(b for b in plan.builds if b.id == bid)
    names = {x.id: x.name for x in plan.builds}
    out = []
    if b.stage and b.cut:
        only = f", in {' and '.join(b.domains)} tests only" if b.domains else ""
        trusted = ", once the check below trusts it" if b.evidence else ""
        out.append(f"Cuts hours per scenario by {b.cut * 100:g}% for {getattr(plan.pools, b.stage).who.lower()}{only}{trusted}.")
    if held := [e.name for e in plan.engagements if bid in e.requires]:
        out.append(f"Runs cannot start without it for {', '.join(held)}.")
    if b.needs:
        out.append(f"Needs {', '.join(names[n] for n in b.needs)} first.")
    if cost := [f"{h:g} h of {getattr(plan.pools, s).who.lower()}" for s, h in b.drain.items() if h]:
        out.append(f"Until it is built, its prototype costs each week: {', '.join(cost)}.")
    return " ".join(out)


def trust(plan: Plan) -> list[dict]:
    rows = []
    for b in plan.builds:
        if not b.evidence:
            continue
        ev = b.evidence
        extra = extra_cases(ev.severe_checked, ev.missed, ev.bar)
        rows.append({"id": b.id, "name": b.name, **ev.model_dump(), "extra": extra,
                     "seen": ev.missed / ev.severe_checked if ev.severe_checked else None,
                     "upper": upper_bound(ev.severe_checked, ev.missed),
                     "extra_hours": None if extra is None else round(extra * ev.hours_per_case, 1)})
    return rows


def _why_late(plan: Plan, order: list[str], e, delivered: int) -> str:
    lim = engine.limit(plan, order, e.id)
    if lim["stage"] is None:
        return "More than one step is short of hours. No single one would fix it."
    if lim["stage"] == "hold":
        names = [b.name for b in plan.builds if b.id in e.requires]
        return f"Runs are held until this is live: {', '.join(names)}. Without the hold, {lim['would_deliver']} of {e.scope}."
    who = getattr(plan.pools, lim["stage"]).who
    return f"Short of {who.lower()}. With enough of them, {lim['would_deliver']} of {e.scope}."


def describe(plan: Plan, order: list[str] | None, compare: list[str] | None = None) -> dict:
    found = search(plan) if order is None else None
    order = found.order if found else order
    built, crew = engine.schedule(plan, order)
    r = engine.simulate(plan, built)
    due = engine.by_due(plan, r)
    kept = r.kept()
    names = {b.id: b.name for b in plan.builds}
    reports = []
    for e in plan.engagements:
        n = math.floor(due[e.id] + engine.EPS)
        row = {"id": e.id, "name": e.name, "domain": e.domain, "must": e.must, "scope": e.scope, "due": e.due,
               "delivered": n, "on_time": e.id in kept, "finish": r.finish[e.id], "why": None, "ways_out": None}
        if not row["on_time"]:
            row["why"] = _why_late(plan, order, e, n)
            row["ways_out"] = engine.ways_out(plan, order, e.id)
        reports.append(row)
    change = None
    if compare is not None:
        gained, lost, more = _compare(plan, engine.run(plan, compare), r)
        change = {"gained": gained, "lost": lost, "more": more}
    engineers = [sum(e.count for e in plan.engineers if e.from_week <= w) for w in range(1, plan.weeks + 1)]
    busy = [sum(crew[i][w] for i in order) for w in range(plan.weeks)]
    return {
        "order": order, "best": found is not None,
        "outcomes": found.outcomes if found else None, "complete": found.complete if found else None,
        "kept": len(kept), "reports": reports, "change": change,
        "this_week": [{"id": i, "name": names[i], "engineers": crew[i][0]} for i in order if crew[i][0]],
        "engineers": engineers, "busy": busy,
        "builds": [{"id": i, "name": names[i], "crew": crew[i], "built": built.get(i), "live": r.live[i],
                    "effect": _effect(plan, i), "why": _why(plan, order, i, r)} for i in order],
        "hold": [{"id": b.id, "name": b.name, "asked_by": b.asked_by, "effort": b.effort, "effect": _effect(plan, b.id),
                  "put_first": _put_first(plan, order, b.id), "reason": _hold(plan, order, b.id, r)}
                 for b in plan.builds if b.id not in order],
        "steps": [{"id": s, "name": STEP[s], "who": getattr(plan.pools, s).who,
                   "waiting": [round(x, 1) for x in r.waiting[k]], "hours": [round(x, 1) for x in r.hours[k]],
                   "used": [round(x, 1) for x in r.used[k]]} for k, s in enumerate(STAGES)],
        "label_hours": [round(x, 1) for x in r.label_hours],
        "trust": trust(plan), "slip": engine.slip(plan, order) if order and kept else None,
    }


def levers(plan: Plan) -> list[dict]:
    """What one more engineer, or a quarter more hours at one step, would buy after planning again from scratch."""
    now = engine.run(plan, search(plan).order)
    rows = []
    for lever in ("engineer", *STAGES):
        raw = plan.model_dump()
        if lever == "engineer":
            raw["engineers"].append({"from_week": 1, "count": 1})
            label = "One more engineer from week 1"
        else:
            pool = raw["pools"][lever]
            extra = pool["hours"] / 4
            pool["hours"] = min(pool["hours"] + extra, 100_000)
            label = f"{pool['who']}: {extra:g} more hours a week"
        # A plan may already hold the most engineer rows allowed; then the first row grows instead.
        if len(raw["engineers"]) > 10:
            raw["engineers"] = [{"from_week": e["from_week"], "count": min(e["count"] + (i == 0), 20)}
                                for i, e in enumerate(raw["engineers"][:10])]
        changed = Plan.model_validate(raw)
        order = search(changed).order
        then = engine.run(changed, order)
        gained, lost, more = _compare(plan, now, then)
        rows.append({"id": lever, "label": label, "kept": len(then.kept()), "gained": gained, "lost": lost,
                     "more": more, "first": next((b.name for b in plan.builds if order and b.id == order[0]), None)})
    return rows
