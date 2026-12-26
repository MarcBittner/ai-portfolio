"""Who does the work this week, and which project makes room for it."""
from dataclasses import dataclass
from itertools import combinations

MAX_TRIES = 4000


@dataclass(frozen=True)
class Person:
    name: str
    knows: tuple[str, ...]
    free: float
    nights: int
    project: str
    days: float


@dataclass(frozen=True)
class Project:
    name: str
    week_cost: float
    copies: bool


class TooMany(Exception):
    pass


def _share(jobs: list[tuple[str, str, float]], room: dict[str, float], knows: dict[str, tuple[str, ...]], tries: list[int]) -> dict[str, str] | None:
    """Gives each job whole to one person who knows the area. Hardest to place first."""
    tries[0] += 1
    if tries[0] > MAX_TRIES:
        raise TooMany
    if not jobs:
        return {}
    able = {j[0]: [n for n in room if j[1] in knows[n] and room[n] >= j[2] - 1e-9] for j in jobs}
    job = min(jobs, key=lambda j: (len(able[j[0]]), -j[2]))
    rest = [j for j in jobs if j is not job]
    for name in sorted(able[job[0]], key=lambda n: (len(knows[n]), -room[n])):
        got = _share(rest, room | {name: room[name] - job[2]}, knows, tries)
        if got is not None:
            return got | {job[0]: name}
    return None


def staff(jobs: list[tuple[str, str, float]], people: list[Person], projects: list[Project], max_nights: int) -> dict:
    """jobs: (id, area, days). A project that would copy the loops waits anyway, so its people are free at no extra cost."""
    held = [x.name for x in projects if x.copies] if jobs else []
    rested = [x for x in people if x.nights <= max_nights]
    knows = {x.name: x.knows for x in rested}

    def room(paused):
        return {x.name: x.free + (x.days if x.project in paused else 0) for x in rested}

    others = [x for x in projects if x.name not in held and any(r.project == x.name for r in rested)]
    choices = [c for n in range(len(others) + 1) for c in combinations(others, n)]
    tries, no = [0], {"ok": False, "who": {}, "held": held, "paused": [], "cost": 0, "spare": {}}
    for c in sorted(choices, key=lambda c: (sum(x.week_cost for x in c), len(c))):
        paused = [*held, *(x.name for x in c)]
        try:
            who = _share(jobs, room(paused), knows, tries)
        except TooMany:
            return no | {"why_not": "No way to share out this work was found among the first few thousand tried."}
        if who is not None:
            left = room(paused)
            for j in jobs:
                left[who[j[0]]] -= j[2]
            return {"ok": True, "who": who, "held": held, "paused": [x.name for x in c], "cost": sum(x.week_cost for x in c),
                    "spare": {k: round(v, 2) for k, v in left.items()}, "why_not": ""}
    return no | {"why_not": _why_not(jobs, people, room([x.name for x in projects]), max_nights)}


def _why_not(jobs, people: list[Person], room: dict[str, float], max_nights: int) -> str:
    for area in dict.fromkeys(j[1] for j in jobs):
        mine = [j for j in jobs if j[1] == area]
        able = [x for x in people if area in x.knows]
        need, longest = sum(j[2] for j in mine), max(j[2] for j in mine)
        if not able:
            return f"Nobody on the team knows {area}."
        rested = [x for x in able if x.name in room]
        if not rested:
            return f"All who know {area} were paged on more than {max_nights} nights last week."
        if sum(room[x.name] for x in rested) < need or max(room[x.name] for x in rested) < longest:
            tired = [x.name for x in able if x.name not in room]
            return (f"The {area} work takes {need:g} days. Even with every project paused, those who know {area} do not have that."
                    + (f" {' and '.join(tired)} rest after too many pages." if tired else ""))
    return "Each area has enough people alone, but not all the work fits into one week together, even with every project paused."
