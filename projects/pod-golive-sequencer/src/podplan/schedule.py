"""Places each task on a person's calendar and remembers what held it back.

The order of the task list is the priority. The first task in that order whose predecessors are placed
takes the earliest free days of its person. Work is counted in whole days. A task pauses where a day is
already taken by one that ranks higher.
"""
import math
from bisect import bisect_left, bisect_right
from datetime import date
from functools import lru_cache
from heapq import heappop, heappush

from .plan import PlanError, workdays

GO_LIVE_WEEKDAYS = (1, 2, 3)  # Tuesday to Thursday: two working days of support before a weekend


def schedule(plan):
    days = workdays(plan)
    people = {p["id"]: p for p in plan["people"]}
    feeds = {f["id"]: f for f in plan["feeds"]}
    calendar = {k: _calendar(days, tuple(p["off"])) for k, p in people.items()}
    booked = {k: {} for k in people}
    placed = {}
    for task in _in_order(plan["tasks"]):
        placed[task["id"]] = _place(task, days, people, feeds, calendar, booked, placed)

    out = {}
    for t in plan["tasks"]:
        p = placed[t["id"]]
        out[t["id"]] = {**{k: t[k] for k in ("id", "name", "implementation", "person", "hours", "feed")},
                        "start": str(days[p["start"]]), "finish": str(days[p["finish"]]),
                        "days": [str(days[i]) for i in p["on"]], "held_by": p["held_by"], "time_off": p["time_off"],
                        "paused_for": p["paused_for"]}
    return {"tasks": out,
            "implementations": {i["id"]: _go_live(i, plan, days, placed) for i in plan["implementations"]}}


def _in_order(tasks):
    """The first task in the list whose predecessors are done comes next, again and again."""
    waits, follows = {}, {t["id"]: [] for t in tasks}
    for n, t in enumerate(tasks):
        waits[n] = len(t["after"])
        for a in t["after"]:
            follows[a].append(n)
    free = [n for n, w in waits.items() if not w]
    while free:
        task = tasks[heappop(free)]
        yield task
        for n in follows[task["id"]]:
            waits[n] -= 1
            if not waits[n]:
                heappush(free, n)


@lru_cache(maxsize=256)
def _calendar(days, off):
    ranges = [r.split("..") for r in off]
    return tuple(i for i, d in enumerate(days) if not any(a <= str(d) <= b for a, b in ranges))


def feed_ready(feed, days):
    """Index of the first day work on this file can start: the working day after it arrives."""
    if feed["state"] == "accepted":
        return 0
    # A file that is not here cannot have arrived in the past, so an overdue one counts as tomorrow.
    arrives = max(date.fromisoformat(feed["expected"]), days[1])
    return bisect_right(days, arrives)


def _place(task, days, people, feeds, calendar, booked, placed):
    ready, held = 0, None
    for a in task["after"]:
        if placed[a]["finish"] + 1 > ready:
            ready, held = placed[a]["finish"] + 1, {"kind": "task", "task": a}
    if task["feed"]:
        at = feed_ready(feeds[task["feed"]], days)
        if at and at >= ready:
            ready, held = at, {"kind": "feed", "feed": task["feed"]}
    own, taken = calendar[task["person"]], booked[task["person"]]
    need = math.ceil(task["hours"] / people[task["person"]]["hours_per_day"] - 1e-9)
    run, blockers = [], []
    for i in own[bisect_left(own, ready):]:
        if len(run) == need:
            break
        if i in taken:
            blockers.append((taken[i], bool(run)))
        else:
            run.append(i)
    if len(run) < need:
        raise PlanError(f"\"{task['name']}\" does not fit into the next three years. Check hours and time off.")
    for i in run:
        taken[i] = task["id"]
    first = [t for t, started in blockers if not started]
    if first:
        held = {"kind": "person", "task": first[-1], "person": task["person"]}
    return {"start": run[0], "finish": run[-1], "on": run, "held_by": held,
            "time_off": not first and run[0] > ready,
            "paused_for": list(dict.fromkeys(t for t, started in blockers if started))}


def _go_live(impl, plan, days, placed):
    own = [t["id"] for t in plan["tasks"] if t["implementation"] == impl["id"]]
    last = max(own, key=lambda k: placed[k]["finish"])
    finish = placed[last]["finish"]
    promised = bisect_left(days, date.fromisoformat(impl["promised"]))
    if finish < promised:
        forecast, late = impl["promised"], 0
    else:
        at = next(i for i in range(finish + 1, len(days)) if days[i].weekday() in GO_LIVE_WEEKDAYS)
        forecast, late = str(days[at]), at - promised
    chain, step = [], last
    while step:
        chain.insert(0, step)
        step = (placed[step]["held_by"] or {}).get("task")
    hours = impl["spent_hours"] + sum(t["hours"] for t in plan["tasks"] if t["implementation"] == impl["id"])
    over = max(0, round(hours - impl["sow_hours"], 2))
    left_out = [f["name"] for f in plan["feeds"] if f.get("left_out") and f["implementation"] == impl["id"]]
    return {"id": impl["id"], "name": impl["name"], "promised": impl["promised"], "forecast": forecast,
            "days_late": late, "spare_days": promised - 1 - finish, "work_ends": str(days[finish]), "chain": chain,
            "sow_hours": impl["sow_hours"], "forecast_hours": round(hours, 2), "hours_over": over,
            "left_out": left_out, "change_request": bool(over or left_out)}
