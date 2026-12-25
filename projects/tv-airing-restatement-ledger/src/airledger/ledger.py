"""Turns the messages that speak into airings, puts each airing on a buy line and adds up the money.

Nothing here looks at arrival times, so the same messages give the same ledger in any order."""
import hashlib
import json
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta

from .messages import DAY, clock, local, short_day

SAME_AIRING = 180  # Seconds between a station's log and a detection that can still be one airing.
SAME_SIGHTING = 10  # Two detections closer than this are one spot seen by two monitors.


@dataclass(eq=False)
class Airing:
    station: str
    date: str
    second: int
    creative: str
    proof: str  # both, log only, no log yet, not in log
    line: str | None = None
    cents: int = 0
    seen: str | None = None

    @property
    def counts(self) -> bool:
        return self.proof != "not in log"


@dataclass
class State:
    airings: list[Airing]
    lines: list[dict]
    holds: list[dict]
    questions: list[str]
    total: int = 0
    spots: int = 0
    fingerprint: str = field(default="")


def _day_number(iso: str) -> int:
    return date.fromisoformat(iso).toordinal() * DAY


def pair(logged: list[int], detected: list[int]) -> dict[int, int]:
    """Pairs two sorted lists of times: as many pairs as possible, then the smallest total gap."""
    pairs, i, j = {}, 0, 0
    while i < len(logged) and j < len(detected):
        # Work through one crowd of nearby times at a time; crowds further apart cannot pair.
        a, b, edge = i, j, min(logged[i], detected[j])
        while True:
            if a < len(logged) and logged[a] - edge <= SAME_AIRING and (b >= len(detected) or logged[a] <= detected[b]):
                edge, a = logged[a], a + 1
            elif b < len(detected) and detected[b] - edge <= SAME_AIRING:
                edge, b = detected[b], b + 1
            else:
                break
        pairs |= {i + x: j + y for x, y in _pair_crowd(logged[i:a], detected[j:b])}
        i, j = a, b
    return pairs


def _pair_crowd(xs: list[int], ys: list[int]) -> list[tuple[int, int]]:
    best = [[(0, 0)] * (len(ys) + 1) for _ in range(len(xs) + 1)]
    for i in range(len(xs) - 1, -1, -1):
        for j in range(len(ys) - 1, -1, -1):
            options = [best[i + 1][j], best[i][j + 1]]
            if (gap := abs(xs[i] - ys[j])) <= SAME_AIRING:
                n, cost = best[i + 1][j + 1]
                options.append((n + 1, cost - gap))
            best[i][j] = max(options)
    out, i, j = [], 0, 0
    while i < len(xs) and j < len(ys):
        gap = abs(xs[i] - ys[j])
        n, cost = best[i + 1][j + 1]
        if gap <= SAME_AIRING and best[i][j] == (n + 1, cost - gap):
            out.append((i, j))
            i, j = i + 1, j + 1
        elif best[i][j] == best[i + 1][j]:
            i += 1
        else:
            j += 1
    return out


def place(airings: list[Airing], lines: list[dict]) -> None:
    """Puts as many airings on lines as the orders allow. The narrowest time window is filled first."""
    lines = sorted(lines, key=lambda x: (x["to"] - x["from"], x["last"] > x["first"], x["line"]))
    taken: dict[str, list[Airing]] = {x["line"]: [] for x in lines}
    full: set[str] = set()  # Lines that a failed search reached. No later search can find room through them.

    def fits(a: Airing) -> list[dict]:
        return [x for x in lines if x["first"] <= a.date <= x["last"] and x["from"] <= a.second < x["to"] and x["line"] not in full]

    for a in airings:
        # Breadth first over lines: a full line may pass one of its airings on to another line.
        queue = [(x, a, None) for x in fits(a)]
        known = {x["line"] for x, _, _ in queue}
        for step in queue:
            line, mover, _ = step
            if len(taken[line["line"]]) < line["spots"]:
                while step:
                    line, mover, before = step
                    if before:
                        taken[before[0]["line"]].remove(mover)
                    taken[line["line"]].append(mover)
                    step = before
                break
            if len(known) == len(lines):
                continue
            for other in taken[line["line"]]:
                for x in fits(other):
                    if x["line"] not in known:
                        known.add(x["line"])
                        queue.append((x, other, step))
        else:
            full |= known
    for x in lines:
        for a in taken[x["line"]]:
            a.line, a.cents = x["line"], x["cents"]


def _airings(logs: dict, detections: list[dict], zones: dict[str, str]) -> list[Airing]:
    logged, detected = defaultdict(list), defaultdict(list)
    for (station, day), body in logs.items():
        for second, creative in body["spots"]:
            logged[station, creative].append((_day_number(day) + second, day, second))
    for d in detections:
        if d["station"] in zones:
            day, second, real = local(d["at"], zones[d["station"]])
            detected[d["station"], d["creative"]].append((real, _day_number(day) + second, day, second))
    out = []
    for group in sorted(logged.keys() | detected.keys()):
        rows, sightings = sorted(logged[group]), []
        for s in sorted(detected[group]):
            if not sightings or s[0] - sightings[-1][0] >= SAME_SIGHTING:
                sightings.append(s)
        # The wall clock jumps back once a year, so real order and wall order differ that night.
        sightings.sort(key=lambda s: (s[1], s[0]))
        pairs = pair([r[0] for r in rows], [s[1] for s in sightings])
        for i, (_, day, second) in enumerate(rows):
            seen = clock(sightings[pairs[i]][3]) if i in pairs else None
            out.append(Airing(group[0], day, second, group[1], "both" if seen else "log only", seen=seen))
        for j, (_, _, day, second) in enumerate(sightings):
            if j not in pairs.values():
                proof = "not in log" if (group[0], day) in logs else "no log yet"
                out.append(Airing(group[0], day, second, group[1], proof, seen=clock(second)))
    return sorted(out, key=lambda a: (a.station, a.date, a.second, a.creative, a.proof))


def resolve(speaks: list[dict], conflicts: list[dict]) -> State:
    by = defaultdict(list)
    for m in speaks:
        by[m["kind"]].append({"station": m["station"], **m["body"], "key": m["key"], "revision": m["revision"]})
    zones = {s["station"]: s["tz"] for s in by["station"]}
    logs = {(x["station"], x["date"]): x for x in by["log"]}
    lines = [{**x, "line": x["key"]} for x in by["line"]]
    airings = _airings(logs, by["detection"], zones)
    groups = defaultdict(list)
    for a in airings:
        if a.counts:
            groups[a.station, a.creative].append(a)
    for (station, creative), group in groups.items():
        place(group, [x for x in lines if x["station"] == station and x["creative"] == creative])

    holds, disputed = [], set()
    for c in conflicts:
        day = c["body"]["date"] if c["kind"] == "log" else None
        disputed.add((c["station"], day))
        cents = sum(a.cents for a in airings if (a.station, a.date) == (c["station"], day))
        what = f"{c['station']} log for {short_day(day)}" if day else f"{c['kind']} {c['key']}"
        ask = "The detector must send one of them with a new id." if c["kind"] == "detection" else "Ask for a higher revision."
        holds.append({"why": "conflict", "station": c["station"], "date": day, "cents": cents,
                      "text": f"{what}: two different messages both say they are revision {c['revision']}. {ask}"
                      if c["kind"] != "detection" else f"{what}: two different messages carry this id. {ask}"})
    needed = set()
    for x in lines:
        if x["spots"] and x["station"] not in zones:
            holds.append({"why": "no time zone", "station": x["station"], "date": None, "cents": 0,
                          "text": f"{x['line']}: no time zone is known for {x['station']}, so its detections cannot be placed."})
        if x["spots"]:
            day, last = date.fromisoformat(x["first"]), date.fromisoformat(x["last"])
            while day <= last:
                needed.add((x["station"], day.isoformat()))
                day += timedelta(days=1)
    for station, day in sorted(needed - logs.keys() - disputed):
        cents = sum(a.cents for a in airings if (a.station, a.date) == (station, day))
        holds.append({"why": "no log", "station": station, "date": day, "cents": cents,
                      "text": f"{station} log for {short_day(day)} has not come."})

    questions = []
    for a in airings:
        where = f"{a.station} {short_day(a.date)} {clock(a.second)} {a.creative}"
        if a.proof == "not in log":
            questions.append(f"{where}: detected, but not in the station's log. Not paid.")
        elif a.line is None:
            questions.append(f"{where}: aired, but no order has room for it. Not paid.")
        elif a.proof == "log only":
            questions.append(f"{where}: in the station's log, but not detected. Paid.")

    rows = []
    for x in sorted(lines, key=lambda x: x["line"]):
        mine = [a for a in airings if a.line == x["line"]]
        rows.append({"line": x["line"], "name": x["name"], "station": x["station"], "creative": x["creative"],
                     "first": x["first"], "last": x["last"], "from": clock(x["from"])[:5], "to": clock(x["to"])[:5],
                     "rate": x["cents"], "ordered": x["spots"], "spots": len(mine), "cents": sum(a.cents for a in mine),
                     "unlogged": sum(a.proof == "no log yet" for a in mine)})
    state = State(airings, rows, holds, questions, sum(r["cents"] for r in rows), sum(r["spots"] for r in rows))
    whole = json.dumps([[vars(a) for a in airings], rows, holds], sort_keys=True)
    state.fingerprint = hashlib.sha256(whole.encode()).hexdigest()[:12]
    return state
