"""Chooses which truck goes to which loading unit, by trying every split. No model takes part in this."""

from dataclasses import dataclass, field, replace
from itertools import pairwise, product

from .site import CRUSHER_RATE, SHOVELS, TRUCKS, WINDOW, clock, minutes

CHOICE = "left unused by the plan"


@dataclass(frozen=True)
class Closure:
    road: str
    start: int
    end: int
    why: str


@dataclass(frozen=True)
class Situation:
    now: int
    trucks: frozenset[str]
    shovels: frozenset[str]
    closures: tuple[Closure, ...] = ()
    clay_limit: int = 12
    positions: dict[str, str] = field(default_factory=lambda: {t.id: t.at for t in TRUCKS.values()})
    end: int = field(init=False)

    def __post_init__(self):
        object.__setattr__(self, "end", self.now + WINDOW)

    def slices(self) -> list[tuple[int, int]]:
        """The window cut wherever a road opens or closes."""
        cuts = {self.now, self.end}
        for c in self.closures:
            cuts |= {t for t in (c.start, c.end) if self.now < t < self.end}
        ordered = sorted(cuts)
        return list(pairwise(ordered))

    def closed(self, road: str, start: int, end: int) -> bool:
        return any(c.road == road and c.start < end and c.end > start for c in self.closures)

    def route(self, shovel: str, start: int, end: int) -> tuple[str, int] | None:
        """The quickest road that is open for the whole slice."""
        return min((r for r in SHOVELS[shovel].routes if not self.closed(r[0], start, end)), key=lambda r: r[1], default=None)


def flow(s: Situation, payload_at: dict[str, int], start: int, end: int) -> tuple[float, float, float]:
    """Ore and waste in tonnes an hour, and the clay percentage of the ore, for total payload parked at each unit."""
    ore = clay = waste = 0.0
    for shovel, payload in payload_at.items():
        way = s.route(shovel, start, end)
        if not payload or way is None:
            continue
        unit = SHOVELS[shovel]
        tonnes = min(payload * 60 / way[1], unit.rate)
        if unit.material == "ore":
            ore += tonnes
            clay += tonnes * unit.clay
        else:
            waste += tonnes
    return min(ore, CRUSHER_RATE), waste, clay / ore if ore else 0.0


def outcome(s: Situation, payload_at: dict[str, int]) -> dict:
    ore = waste = worst = 0.0
    for start, end in s.slices():
        o, w, clay = flow(s, payload_at, start, end)
        ore += o * (end - start) / 60
        waste += w * (end - start) / 60
        worst = max(worst, clay)
    return {"ore": ore, "waste": waste, "clay": worst}


def _splits(count: int, places: int):
    if places == 0:
        yield ()
        return
    for here in range(count + 1):
        for rest in _splits(count - here, places - 1):
            yield (here, *rest)


def make_plan(s: Situation) -> tuple[dict[str, str], Situation] | None:
    """Most ore the crusher can take, then most waste, then fewest trucks moved. None when nothing can be hauled.

    A longer road is sometimes the better one, because it slows down the clay. So the plan may also leave Ramp B unused,
    and the situation that comes back says so. Without this, closing a road could make a plan look better.
    """
    best = None
    for option in (s, without_ramp_b(s)):
        found = _best_split(option)
        if found and (best is None or found[0][:2] > best[0][:2]):
            best = (*found, option)
    return best and (best[1], best[2])


def without_ramp_b(s: Situation) -> Situation:
    return replace(s, closures=(*s.closures, Closure("Ramp B", s.now, s.end, CHOICE)))


def _best_split(s: Situation) -> tuple[tuple, dict[str, str]] | None:
    kinds = sorted({TRUCKS[t].payload for t in s.trucks}, reverse=True)
    options = []
    reachable = [u for u in SHOVELS if u in s.shovels and any(s.route(u, *part) for part in s.slices())]
    for payload in kinds:
        units = [u for u in reachable if SHOVELS[u].largest_truck >= payload]
        count = sum(TRUCKS[t].payload == payload for t in s.trucks)
        options.append([(payload, dict(zip(units, split, strict=True))) for split in _splits(count, len(units))])
    best, chosen = None, None
    for combination in product(*options):
        load = dict.fromkeys(SHOVELS, 0)
        kept = used = 0
        for payload, split in combination:
            for unit, count in split.items():
                load[unit] += payload * count
                used += count
                kept += min(count, sum(s.positions[t] == unit and TRUCKS[t].payload == payload for t in s.trucks))
        result = outcome(s, load)
        if result["clay"] > s.clay_limit + 1e-9 or not used:
            continue
        # Rounding to a tonne keeps a truck from being moved for a gain nobody could measure.
        rank = (round(result["ore"]), round(result["waste"]), kept, -used)
        if best is None or rank > best:
            best, chosen = rank, combination
    if chosen is None or not (best[0] or best[1]):
        return None
    plan: dict[str, str] = {}
    for payload, split in chosen:
        mine = sorted(t for t in s.trucks if TRUCKS[t].payload == payload)
        room = dict(split)
        for truck in mine:
            if room.get(s.positions[truck]):
                plan[truck] = s.positions[truck]
                room[s.positions[truck]] -= 1
        spare = [t for t in mine if t not in plan]
        for unit, count in room.items():
            for _ in range(count):
                plan[spare.pop(0)] = unit
        plan |= dict.fromkeys(spare, "parked")
    return best, dict(sorted(plan.items()))


def moves(plan: dict[str, str], positions: dict[str, str]) -> list[dict]:
    return [{"truck": t, "from": positions[t], "to": to} for t, to in plan.items() if to != positions[t]]


def judge(s: Situation, plan: dict[str, str]) -> dict:
    """Checks a plan truck by truck, without using how it was made. Any plan can be judged, not only ours."""
    faults, waits = [], []
    ore = waste = 0.0
    worst = 0.0
    timeline = []
    for truck, unit in plan.items():
        if unit == "parked":
            continue
        if truck not in s.trucks:
            faults.append(f"{truck} is not available.")
        elif unit not in s.shovels:
            faults.append(f"{truck} is sent to {unit}, which is down.")
        elif TRUCKS[truck].payload > SHOVELS[unit].largest_truck:
            faults.append(f"{unit} cannot load a {TRUCKS[truck].payload} t truck ({truck}).")
    working = {t: u for t, u in plan.items() if u != "parked" and t in s.trucks and u in s.shovels}
    for start, end in s.slices():
        by_unit: dict[str, float] = {}
        roads = {}
        for truck, unit in working.items():
            way = s.route(unit, start, end)
            if way:
                roads[unit] = way[0]
                by_unit[unit] = by_unit.get(unit, 0) + TRUCKS[truck].payload / way[1] * 60
            elif (unit, start, end) not in waits:
                waits.append((unit, start, end))
        loaded = {u: min(rate, SHOVELS[u].rate) for u, rate in by_unit.items()}
        ore_rate = sum(r for u, r in loaded.items() if SHOVELS[u].material == "ore")
        clay = sum(r * SHOVELS[u].clay for u, r in loaded.items() if SHOVELS[u].material == "ore") / ore_rate if ore_rate else 0
        worst = max(worst, clay)
        ore += min(ore_rate, CRUSHER_RATE) * (end - start) / 60
        waste += sum(r for u, r in loaded.items() if SHOVELS[u].material == "waste") * (end - start) / 60
        timeline.append({"from": clock(start), "to": clock(end), "roads": roads, "ore_rate": round(min(ore_rate, CRUSHER_RATE)),
                         "clay": round(clay, 1)})
    for unit in {u for u, _, _ in waits}:
        if sum(u == unit for u, _, _ in waits) == len(s.slices()):
            faults.append(f"No open road from {unit} in the whole window.")
    if worst > s.clay_limit + 1e-9:
        faults.append(f"Clay in the crusher feed reaches {worst:.1f}%. The limit is {s.clay_limit}%.")
    return {"ore": round(ore), "waste": round(waste), "clay": round(worst, 1), "faults": faults,
            "waits": [f"Trucks at {u} wait from {clock(a)} to {clock(b)}: no open road." for u, a, b in waits], "timeline": timeline}


def alternatives(s: Situation) -> list[dict]:
    """What people do by habit in this spot, judged by the same checks."""
    waiting = {t: (s.positions[t] if s.positions[t] in s.shovels else "parked") for t in sorted(s.trucks)}
    ore_units = [u for u in SHOVELS if u in s.shovels and SHOVELS[u].material == "ore"]
    out = [{"name": "Let the trucks of the stopped unit wait" if "parked" in waiting.values() else "Leave all trucks where they are",
            "plan": waiting}]
    if ore_units and "parked" in waiting.values():
        nearest = min(ore_units, key=lambda u: (s.route(u, s.now, s.now + 1) or ("", 999))[1])
        out.append({"name": f"Send them all to {nearest}, the shortest haul",
                    "plan": {t: nearest if u == "parked" else u for t, u in waiting.items()}})
    return [{**a, **judge(s, a["plan"])} for a in out]


def situation(now: int, state: dict, blast: dict | None, rules: dict[str, int],
              positions: dict[str, str] | None = None) -> tuple[Situation, list[str]]:
    """Joins what was read into one picture. What is unknown is taken at its worst."""
    end = now + WINDOW
    notes, closures = [], []

    def out(asset: str) -> bool:
        # A fitter's estimate is not a release: only a newer line puts equipment back to work.
        return asset in state and state[asset].state == "down"

    for asset, fact in state.items():
        if fact.state == "closed" and (fact.until is None or minutes(fact.until) > now):
            closures.append(Closure(asset, now, minutes(fact.until) if fact.until else end, f"log line {fact.line}"))
    if blast is None:
        closures.append(Closure("Ramp B", now, end, "blast time unknown"))
        notes.append("The blast schedule is unknown, so Ramp B, the road by the blast area, counts as closed for the whole window.")
    else:
        at = minutes(blast["at"])
        for road, distance in blast["distance_m"].items():
            if distance <= rules["exclusion_m"]:
                closures.append(Closure(road, at - rules["close_before"], at + rules["open_after"], f"blast {blast['at']}"))
    s = Situation(now, frozenset(t for t in TRUCKS if not out(t)), frozenset(u for u in SHOVELS if not out(u)),
                  tuple(c for c in closures if c.end > now and c.start < end), rules["clay_limit"],
                  positions or {t.id: t.at for t in TRUCKS.values()})
    return s, notes
