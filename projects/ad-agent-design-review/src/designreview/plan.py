"""Finds the cheapest set of controls that closes every path and stays inside the limits.

Every working set must contain at least one control able to touch the first open path, so the search
branches on exactly those, cheapest total first. The first closed set it takes off the queue is the cheapest.
"""
import heapq
import time
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass

from . import catalogue as cat
from . import flow
from .design import Design

MAX_STATES = 6000


class TooLarge(RuntimeError):
    def __init__(self):
        super().__init__("This design has too many ways to fix it. Split it into smaller agents.")


# Computing time of this thread, not the clock: a busy machine must not turn a small design into a refused one.
_deadline: ContextVar = ContextVar("deadline", default=None)


@contextmanager
def time_limit(seconds: float):
    token = _deadline.set(time.thread_time() + seconds)
    try:
        yield
    finally:
        _deadline.reset(token)


@dataclass(frozen=True)
class Plan:
    placed: frozenset
    first_year_usd: float


def cost(d: Design, placed: frozenset, built: frozenset = frozenset(), weeks: dict | None = None) -> float:
    weeks = weeks or {}
    build = sum(weeks.get(u, cat.CONTROLS[u].weeks) for u in {u for _, u in placed} - built)
    running = flow.metrics(d, placed).monthly_usd - flow.metrics(d, frozenset()).monthly_usd
    return (build + len(placed) * cat.ATTACH_WEEKS) * cat.WEEK_USD + 12 * running


def parts(d: Design, placed: frozenset, built: frozenset, weeks: dict | None) -> dict:
    """What cost() adds up, for the change from what is in the design now."""
    def build(chosen):
        return sum((weeks or {}).get(u, cat.CONTROLS[u].weeks) for u in {u for _, u in chosen} - built)
    return {"build_weeks": build(placed) - build(d.placed),
            "attach_weeks": (len(placed) - len(d.placed)) * cat.ATTACH_WEEKS,
            "running_usd": flow.metrics(d, placed).monthly_usd - flow.metrics(d, d.placed).monthly_usd}


def _upstream(d: Design, sid: str) -> set:
    seen, todo = set(), [sid]
    while todo:
        x = todo.pop()
        if x not in seen:
            seen.add(x)
            todo += d.steps[x].sources
    return seen


def choices(d: Design, f: flow.Finding, offers) -> list:
    """Every control that could have any effect on this path."""
    at = _upstream(d, f.origin) if d.steps[f.origin].kind == "memory" else {f.origin}
    wanted = {"leak": {"fixed_choices"}, "steer": {"approval"}, "alone": {"approval", "bounded_undo"},
              "region": {"region_lock"}}[f.rule]
    inside = {"caller_identity", "reason_codes", "typed_reader", "cohorts", "caller_memory"} if f.rule != "alone" else set()
    return [p for p in offers if (p[0] == f.sink and p[1] in wanted) or (p[0] in at and p[1] in inside)]


def solve(d: Design, start: frozenset | None = None, built: frozenset = frozenset(), weeks: dict | None = None,
          allowed=None, lifted: str = "", by: str = "") -> Plan | None:
    """by: a limit to make as small as possible instead of the cost."""
    start = d.placed if start is None else start
    offers = [p for p in flow.offers(d) if allowed is None or p[1] in allowed]
    base = cost(d, start, built, weeks)

    def score(placed):
        money = cost(d, placed, built, weeks) - base
        return (getattr(flow.metrics(d, placed), by), money) if by else (money, 0)

    heap, seen = [(score(start), sorted(start))], {start}
    until = _deadline.get()
    while heap:
        if until and time.thread_time() > until:
            raise TooLarge
        value, now = heapq.heappop(heap)
        placed = frozenset(now)
        if flow.over(d, placed, lifted):
            continue  # controls only add time, money and hours, so nothing beyond this set fits either
        open_paths = flow.findings(d, placed)
        if not open_paths:
            return Plan(placed, value[1] if by else value[0])
        options = [[p for p in choices(d, f, offers) if p not in placed] for f in open_paths]
        for p in min(options, key=len):
            bigger = placed | {p}
            if bigger not in seen:
                seen.add(bigger)
                if len(seen) > MAX_STATES:
                    raise TooLarge
                heapq.heappush(heap, (score(bigger), sorted(bigger)))
    return None


def unclosable(d: Design) -> list[flow.Finding]:
    """Paths that stay open with every control in place."""
    return flow.findings(d, frozenset(flow.offers(d)))


def nearest(d: Design) -> list[dict]:
    """For each limit: the smallest value at which some fix fits, the other limits unchanged."""
    out = []
    for limit in d.limits:
        p = solve(d, frozenset(), lifted=limit, by=limit)
        if p:
            out.append({"limit": limit, "now": d.limits[limit], "needs": getattr(flow.metrics(d, p.placed), limit),
                        "placed": p.placed})
    return out


LIMIT_WORDS = {"p95_ms": "{:,.0f} ms", "monthly_usd": "${:,.0f} a month", "reviewer_hours_per_day": "{:,.1f} reviewer hours a day"}


def _item(p) -> dict:
    return {"at": p[0], "use": p[1]}


def in_order(d: Design, placed) -> list:
    steps = list(d.steps)
    return sorted(placed, key=lambda p: (steps.index(p[0]), p[1]))


def _together(d: Design, built, weeks) -> dict:
    """The cheapest fix when no limit counts, and which limits it would need to move."""
    limits = d.limits
    d.limits = dict.fromkeys(limits, float("inf"))
    try:
        free = solve(d, frozenset(), built, weeks)
    finally:
        d.limits = limits
    m = flow.metrics(d, free.placed)
    return {"needs": {k: getattr(m, k) for k in flow.over(d, free.placed)}, "controls": [_item(p) for p in in_order(d, free.placed)]}


def advise(d: Design, built: frozenset = frozenset(), weeks: dict | None = None) -> dict:
    """The recommendation, and for each open path what every other choice would have cost."""
    found = flow.findings(d, d.placed)
    out = {"state": "fix", "adds": [], "removes": [], "first_year_usd": 0, "nearest": [], "together": None, "stuck": [], "options": []}
    if not found and not flow.over(d, d.placed):
        return out | {"state": "ready"}
    best = solve(d, built=built, weeks=weeks)
    if not best:
        fresh = solve(d, frozenset(), built, weeks)
        if fresh:
            best = Plan(fresh.placed, cost(d, fresh.placed, built, weeks) - cost(d, d.placed, built, weeks))
    if not best:
        stuck = unclosable(d)
        if stuck:
            return out | {"state": "stuck", "stuck": [
                {"origin": f.origin, "sink": f.sink, "title": f.title, "advice": _advice(d, f)} for f in stuck]}
        near = [{"limit": n["limit"], "now": n["now"], "needs": n["needs"],
                 "controls": [_item(p) for p in in_order(d, n["placed"])]} for n in nearest(d)]
        return out | {"state": "limits", "nearest": near, "together": None if near else _together(d, built, weeks)}
    out |= {"adds": [_item(p) for p in in_order(d, best.placed - d.placed)],
            "removes": [_item(p) for p in in_order(d, d.placed - best.placed)],
            "first_year_usd": best.first_year_usd,
            "parts": parts(d, best.placed, built, weeks), "after": vars(flow.metrics(d, best.placed))}
    offers, priced = flow.offers(d), {}
    whole = cost(d, best.placed, built, weeks)
    for f in found:
        for at, use in choices(d, f, offers):
            p = (at, use)
            if p in best.placed or p in d.placed or p in priced:
                continue
            priced[p] = _why_not_chosen(d, p, whole, built, weeks)
    out["options"] = [_item(p) | why for p, why in priced.items()]
    ruled_out = {}
    for f in found:
        for use in ("caller_identity", "cohorts"):
            why = flow.why_not(d, f.origin, use)
            if "must_have" in why:
                ruled_out[f.origin, use] = {"fits": False, "why": why}
    out["options"] += [_item(p) | why for p, why in ruled_out.items()]
    return out


def _why_not_chosen(d, p, whole, built, weeks) -> dict:
    try:
        forced = solve(d, frozenset({p}), built, weeks)
    except TooLarge:
        return {"fits": False, "why": "Not priced: too many combinations to try."}
    if forced:
        extra = cost(d, forced.placed, built, weeks) - whole
        return {"fits": True, "why": f"The cheapest fix that contains it costs ${extra:,.0f} more in the first year."
                if extra >= 1 else "Costs the same. Either choice is fine."}
    alone = flow.over(d, frozenset({p}))
    if alone:
        m = flow.metrics(d, frozenset({p}))
        words = [f"{LIMIT_WORDS[k].format(getattr(m, k))} (limit {d.limits[k]:,.0f})" for k in alone]
        return {"fits": False, "why": f"With this control the design needs {' and '.join(words)}."}
    return {"fits": False, "why": "No set that contains it stays inside the limits."}


def _advice(d: Design, f: flow.Finding) -> str:
    s = d.steps[f.origin]
    if s.kind == "read" and s.must_have:
        if "viewers" in f.labels:
            return f"Drop must_have on {s.id} so that groups of households are enough, or do not pass it on to {f.sink}."
        return (f"The answer is said to need the raw rows of {s.id}. If a reason is enough, add codes to the step, "
                "for example codes: [BELOW_FLOOR, OUTBID].")
    if s.what == "user_request":
        return f"The caller's own words reach {f.sink}. Give {f.sink} its input from another step."
    return f"No control takes this out of {s.id}. Do not pass it on to {f.sink}, or split the agent in two."
