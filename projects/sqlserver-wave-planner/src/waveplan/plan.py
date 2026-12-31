"""Waves from the dependencies, dates from the number of engineers and the week off."""
import math
from datetime import date, timedelta

START = date(2027, 2, 1)


def waves(objects: list[dict]) -> list[list[dict]]:
    """Wave N holds the objects whose longest chain of dependencies is N steps long."""
    by_name = {o["name"]: o for o in objects}
    level: dict[str, int] = {}
    open_names: set[str] = set()

    def depth(name: str) -> int:
        if name in level:
            return level[name]
        if name in open_names:
            raise ValueError(f"objects depend on each other in a circle at {name}")
        open_names.add(name)
        level[name] = 1 + max((depth(n) for n in by_name[name]["needs"]), default=-1)
        open_names.discard(name)
        return level[name]

    for o in objects:
        depth(o["name"])
    return [[o for o in objects if level[o["name"]] == n] for n in range(max(level.values()) + 1)]


def schedule(layers: list[list[dict]], engineers: int, done: str | None = None):
    """Longest job first to whoever is free; a wave starts when the one before it is finished. Times are in days of work."""
    clock, result = 0.0, []
    for layer in layers:
        free = [clock] * engineers
        jobs = []
        for o in sorted(layer, key=lambda o: (-o["days"], o["name"])):
            days = 0.0 if o["name"] == done else o["days"]
            who = min(range(engineers), key=lambda i: free[i])
            jobs.append({"name": o["name"], "start": free[who], "end": free[who] + days, "engineer": who + 1})
            free[who] += days
        end = max(free)
        result.append({"start": clock, "end": end, "jobs": jobs})
        clock = end
    return result, clock


def working_days(count: int, week_off: date | None) -> list[date]:
    out, day = [], START
    while len(out) < count:
        if day.weekday() < 5 and not (week_off and 0 <= (day - week_off).days < 7):
            out.append(day)
        day += timedelta(days=1)
    return out


def waiting_on(objects: list[dict], name: str) -> int:
    found = {name}
    while True:
        more = {o["name"] for o in objects if o["name"] not in found and found & set(o["needs"])}
        if not more:
            return len(found) - 1
        found |= more


def week_choices() -> list[date]:
    return [START + timedelta(weeks=n) for n in range(16)]


def make_plan(objects: list[dict], engineers: int, week_off: date | None) -> dict:
    layers = waves(objects)
    timed, total = schedule(layers, engineers)
    days = working_days(math.ceil(total) + 1, week_off)

    def first(t: float) -> str:
        return days[math.floor(t)].isoformat()

    def last(t: float) -> str:
        return days[max(math.ceil(t) - 1, 0)].isoformat()

    # The holder: the object that, already done, would pull the end forward the most.
    saved = {o["name"]: math.ceil(total) - math.ceil(schedule(layers, engineers, done=o["name"])[1]) for o in objects}
    best = max(saved.values())
    holder = None
    if best > 0:
        name = max((n for n in saved if saved[n] == best), key=lambda n: (waiting_on(objects, n), n))
        holder = {"name": name, "saves": best, "waiting": waiting_on(objects, name)}
    info = {o["name"]: o for o in objects}
    return {
        "engineers": engineers,
        "week_off": week_off.isoformat() if week_off else None,
        "start": first(0),
        "end": last(total),
        "working_days": math.ceil(total),
        "holder": holder,
        "counts": {s: sum(o["status"] == s for o in objects) for s in ("auto", "finish", "rewrite")},
        "total": len(objects),
        "waves": [
            {
                "number": n + 1,
                "start": first(w["start"]),
                "end": last(w["end"]),
                "objects": [
                    {"name": j["name"], "kind": info[j["name"]]["kind"], "status": info[j["name"]]["status"],
                     "days": info[j["name"]]["days"], "engineer": j["engineer"]}
                    for j in sorted(w["jobs"], key=lambda j: (-info[j["name"]]["days"], j["name"]))
                ],
            }
            for n, w in enumerate(timed)
        ],
    }
