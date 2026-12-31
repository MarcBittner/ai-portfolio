"""Walk a restart plan minute-segment by minute-segment and ask Erlang B whether the calls still fit."""

import math
from itertools import pairwise

from . import fleet
from .erlang import blocking, lines_needed, max_load

CERTAINTY = 0.99


def drain_minutes(calls_running: int, call_minutes: float) -> float:
    """Minutes until the last running call has ended, with 99 % certainty (call lengths spread exponentially)."""
    if calls_running <= 0:
        return 0.0
    return -call_minutes * math.log(1 - CERTAINTY ** (1 / calls_running))


def erlangs(hour: int, share: float) -> float:
    return fleet.CALLS[hour] * share * fleet.call_minutes(hour) / 60


def order() -> list[tuple[int, str]]:
    """All 24 servers, spread so that any run of neighbours takes each place in proportion to its size."""
    slots = [((i + 0.5) / p.servers, k, f"{p.short}-{i + 1}") for k, p in enumerate(fleet.PLACES)
             for i in range(p.servers)]
    return [(k, name) for _, k, name in sorted(slots)]


def timeline(at_once: int, start_minute: int) -> list[dict]:
    """Batches one after another: empty the servers, restart them, take the next ones."""
    servers, now, batches = order(), start_minute, []
    for first in range(0, len(servers), at_once):
        group = servers[first : first + at_once]
        hour = now // 60
        drain = max(
            drain_minutes(
                min(fleet.LINES_PER_SERVER, math.ceil(erlangs(hour, fleet.PLACES[k].share) / fleet.PLACES[k].servers)),
                fleet.call_minutes(hour),
            )
            for k, _ in group
        )
        end = now + math.ceil(drain) + fleet.RESTART_MINUTES
        out = [sum(1 for k, _ in group if k == i) for i in range(len(fleet.PLACES))]
        batches.append({"start": now, "end": end, "drain": math.ceil(drain), "out": out,
                        "servers": [name for _, name in group]})
        now = end
    return batches


def shares(failed: int | None) -> list[float]:
    """Each place's part of the calls; a failed data center's calls go to the others by their size."""
    if failed is None:
        return [p.share for p in fleet.PLACES]
    others = sum(p.servers for i, p in enumerate(fleet.PLACES) if i != failed)
    lost = fleet.PLACES[failed].share
    return [0.0 if i == failed else p.share + lost * p.servers / others for i, p in enumerate(fleet.PLACES)]


def segment(hour: int, out: list[int], failed: int | None, rent: bool) -> dict:
    """One stretch of time with the same servers out: load, lines and turned-away calls at every place."""
    per_call = fleet.call_minutes(hour) / 60
    share = shares(failed)
    load = [fleet.CALLS[hour] * s * per_call for s in share]
    lines = [0 if i == failed else (p.servers - out[i]) * fleet.LINES_PER_SERVER for i, p in enumerate(fleet.PLACES)]
    rented = 0
    if rent:
        cloud = len(fleet.PLACES) - 1
        carry = [max_load(n, fleet.TARGET) for n in lines]
        excess = [max(0.0, load[i] - carry[i]) if i != cloud else 0.0 for i in range(len(fleet.PLACES))]
        most = max_load(lines[cloud] + fleet.RENT_LIMIT * fleet.LINES_PER_SERVER, fleet.TARGET)
        moved = min(sum(excess), max(0.0, most - load[cloud]))
        if sum(excess):
            for i, e in enumerate(excess):
                load[i] -= moved * e / sum(excess)
        load[cloud] += moved
        while rented < fleet.RENT_LIMIT and load[cloud] > max_load(
            lines[cloud] + rented * fleet.LINES_PER_SERVER, fleet.TARGET
        ):
            rented += 1
        lines[cloud] += rented * fleet.LINES_PER_SERVER
    cells = []
    for i in range(len(fleet.PLACES)):
        calls = load[i] / per_call
        chance = blocking(load[i], lines[i])
        cells.append({"load": load[i], "lines": lines[i], "calls": calls, "turned_away": calls * chance,
                      "ok": chance <= fleet.TARGET + 1e-12})
    return {"cells": cells, "rented": rented}


def walk(batches: list[dict], failed: int | None, rent: bool) -> list[dict]:
    """The work hour by hour. Calls turned away are counted for the minutes each set of servers is out."""
    first, last = batches[0]["start"] // 60, (batches[-1]["end"] - 1) // 60
    hours = []
    for hour in range(first, last + 1):
        begin, stop = hour * 60, hour * 60 + 60
        cuts = sorted({begin, stop, *(t for b in batches for t in (b["start"], b["end"]) if begin < t < stop)})
        total = [{"calls": 0.0, "turned_away": 0.0, "load": 0.0, "lines": 0, "ok": True, "worst": -1.0}
                 for _ in fleet.PLACES]
        rented = 0
        for a, z in pairwise(cuts):
            out = next((b["out"] for b in batches if b["start"] <= a < b["end"]), [0] * len(fleet.PLACES))
            seg = segment(hour, out, failed, rent)
            rented = max(rented, seg["rented"])
            for t, c in zip(total, seg["cells"]):
                t["calls"] += c["calls"] * (z - a) / 60
                t["turned_away"] += c["turned_away"] * (z - a) / 60
                t["ok"] &= c["ok"]
                # load and lines shown are those of the tightest stretch of the hour
                worst = blocking(c["load"], c["lines"])
                if worst > t["worst"]:
                    t.update(worst=worst, load=c["load"], lines=c["lines"])
        hours.append({"hour": hour, "rented": rented, "places": total})
    return hours


def first_short(hours: list[dict]) -> int | None:
    return next((h["hour"] for h in hours if not all(c["ok"] for c in h["places"])), None)


def check(at_once: int, start: int, dc_failure: bool, rent: bool) -> dict:
    batches = timeline(at_once, (fleet.FIRST_START + start) * 60)
    cases = [None] + ([i for i, p in enumerate(fleet.PLACES) if p.data_center] if dc_failure else [])
    walks = {f: walk(batches, f, rent) for f in cases}

    def severity(f):
        short = first_short(walks[f])
        if short is None:
            return (1, 0, -sum(h["rented"] for h in walks[f]))
        lost = sum(c["turned_away"] for h in walks[f] if h["hour"] == short for c in h["places"] if not c["ok"])
        return (0, short, -lost)

    worst = min(cases, key=severity)
    short_hour = first_short(walks[worst])
    # Rented servers are booked ahead, so each hour needs the most that any one case would use.
    booked = [max(walks[f][n]["rented"] for f in cases) for n in range(len(walks[None]))]

    hours = []
    for n, h in enumerate(walks[worst]):
        hours.append({
            "label": fleet.label(h["hour"] * 60),
            "rented": booked[n],
            "places": [{
                "calls": round(c["calls"]),
                "load": c["load"],
                "lines": c["lines"],
                "needed": lines_needed(c["load"], fleet.TARGET),
                "turned_away": 0 if c["ok"] else max(1, round(c["turned_away"])),
                "ok": c["ok"],
            } for c in h["places"]],
        })

    refusal = None
    if short_hour is not None:
        row = hours[short_hour - walks[worst][0]["hour"]]
        bad = [(c["turned_away"], i) for i, c in enumerate(row["places"]) if not c["ok"]]
        count, at = max(bad)
        refusal = {
            "hour": row["label"],
            "place": fleet.PLACES[at].name,
            "turned_away": count,
            "calls": row["places"][at]["calls"],
            "failed": None if worst is None else fleet.PLACES[worst].name,
        }

    server_hours = sum(booked)
    return {
        "safe": short_hour is None,
        "first_short": refusal,
        "shown_failure": None if worst is None else fleet.PLACES[worst].name,
        "ends": fleet.label(batches[-1]["end"]),
        "minutes": batches[-1]["end"] - batches[0]["start"],
        "server_hours": server_hours,
        "rented_peak": max(booked),
        "cost": round(server_hours * fleet.PRICE_PER_HOUR, 2),
        "hours": hours,
        "batches": [{"start": fleet.label(b["start"]), "end": fleet.label(b["end"]), "drain": b["drain"],
                     "servers": b["servers"]} for b in batches],
    }
