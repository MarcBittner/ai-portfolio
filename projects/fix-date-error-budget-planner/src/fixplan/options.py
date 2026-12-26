"""Tries each concession a manager could ask for by planning the two weeks again with it."""
import math
import time
from collections.abc import Callable
from itertools import combinations

from .model import HORIZON, Change, Week, closed, due_index, fmt
from .plan import cost, cost_of, report, solve, why_not

ORDER = {"planned": 0, "can wait": 0, "late": 1, "missed": 2}
SAYS = {"budget": "the error budget still stops it", "people": "nobody has the hours", "access": "nobody has access",
        "no window": "there is still no window before the date", "notice": "there is still not enough notice",
        "freeze": "the freeze still covers the days before the date"}
MOST_TOLD = ("budget", "access", "people", "freeze", "notice", "no window")
SEARCH_SECONDS = 6
TIE = 0.5  # points: more than the solver's small preferences can add up to
Step = tuple[str, str, Callable[[Week], None]]


def steps(week: Week, c: Change, base: dict) -> list[Step]:
    client = week.client(c.client)
    last = min(due_index(week, c), HORIZON - 1)
    out: list[Step] = []

    def extra(d):
        return lambda w: w.client(client.id).extra_days.append(d)

    def access(eid):
        return lambda w: next(e for e in w.engineers if e.id == eid).access.append(client.id)

    def more(eid, wk, n):
        def do(w):
            e = next(e for e in w.engineers if e.id == eid)
            e.hours[wk] = min(60, e.hours[wk] + n)
        return do

    for d in range(last + 1):
        if why := closed(week, client.id, d):
            kind = "a window inside the freeze" if why == "freeze" else "an extra window"
            out.append((f"Open {kind} on {fmt(week.day(d))}", "client", extra(d)))
    if client.reserve_pct and client.planned_counts:
        out.append((f"Use the reserve for {client.name}", "you",
                    lambda w: setattr(w.client(client.id), "reserve_pct", 0)))
    for e, row in zip(week.engineers, base["people"], strict=True):
        if client.id not in e.access:
            out.append((f"Get {e.name} access to {client.name}", "you", access(e.id)))
            continue
        for wk in range(last // 7 + 1):
            short = math.ceil(c.hours - (e.hours[wk] - row["used"][wk]) - 1e-6)
            if short > 0 and e.hours[wk] + short <= 60:
                hours = "hour" if short == 1 else "hours"
                out.append((f"Give {e.name} {short} more {hours} in week {wk + 1}", "you", more(e.id, wk, short)))
    return out


def days_before(week: Week, c: Change) -> range:
    return range(min(due_index(week, c), HORIZON - 1) + 1)


def blocked(whys: set[str]) -> str:
    return SAYS[next(w for w in MOST_TOLD if w in whys)]


def alone(week: Week, c: Change) -> str:
    """What stops c by its date even in an otherwise empty plan, or an empty string."""
    whys = {why_not(week, {}, c, d)[0] for d in days_before(week, c)}
    return "" if "" in whys else blocked(whys)


def attempt(week: Week, c: Change, chosen: tuple[Step, ...], before: dict) -> dict:
    trial = week.model_copy(deep=True)
    for _, _, do in chosen:
        do(trial)
    out = {"label": " and ".join([chosen[0][0], *(s[0][0].lower() + s[0][1:] for s in chosen[1:])]),
           "who": "client" if any(s[1] == "client" for s in chosen) else "you", "helps": False, "hurts": []}
    if stop := alone(trial, c):
        return {**out, "effect": stop}
    result = solve(trial)
    placed = result.placed
    if not result.proven and (c.id not in placed or placed[c.id][0] > due_index(trial, c)):
        return {**out, "effect": "the planner ran out of time on it", "unsure": True}
    if c.id not in placed or placed[c.id][0] > due_index(trial, c):
        return {**out, "effect": blocked({why_not(trial, placed, c, d)[0] for d in days_before(trial, c)})}
    after = {r["id"]: r for r in report(trial, result)["changes"]}
    hurts = [r["title"] for r in after.values() if ORDER[r["state"]] > ORDER[before[r["id"]]["state"]]]
    total = sum(cost_of(trial, x, placed[x.id][0] if x.id in placed else None) for x in trial.changes)
    return {**out, "helps": True, "hurts": hurts, "total": total, "week": trial.model_dump(mode="json"),
            "effect": f"goes out on {after[c.id]['day_label']} with {after[c.id]['engineer']}"}


def hopeless(week: Week, c: Change, single: list[Step], now: float) -> bool:
    """True when no mix of the steps can save the date. Each step only loosens a rule, so a plan made with some of them
    is also allowed with all of them. If keeping the date then still loses more points than today's plan, none will."""
    everything = week.model_copy(deep=True)
    for _, _, do in single:
        do(everything)
    kept = solve(everything, c.id)
    return kept.proven and (c.id not in kept.placed or cost(everything, kept.placed) > now + TIE)


def find(week: Week, change_id: str) -> dict | None:
    c = week.change(change_id)
    if c is None:
        return None
    today = solve(week)
    base = report(week, today)
    before = {r["id"]: r for r in base["changes"]}
    if before[c.id]["state"] not in ("late", "missed"):
        return {"id": c.id, "options": []}
    if due_index(week, c) < 0:
        return {"id": c.id, "options": [], "passed": True}
    single = steps(week, c, base)
    stop, cut, tried = time.monotonic() + SEARCH_SECONDS, False, []
    for s in single:
        if cut := time.monotonic() > stop:
            break
        tried.append(attempt(week, c, (s,), before))
    good = [t for t in tried if t["helps"]]
    cut = cut or not good and any(t.get("unsure") for t in tried)
    none = not good and not cut and hopeless(week, c, single, cost(week, today.placed))
    if not good and not cut and not none:
        unsure = False
        for pair in combinations(single, 2):
            if cut := time.monotonic() > stop:
                break
            got = attempt(week, c, pair, before)
            unsure = unsure or got.get("unsure", False)
            if got["helps"]:
                good.append(got)
            if len(good) == 3:
                break
        cut = cut or not good and unsure
    good.sort(key=lambda t: (len(t["hurts"]), round(t["total"], 1)))
    return {"id": c.id, "cut": cut, "none": none, "options": good + [t for t in tried if not t["helps"]]}
