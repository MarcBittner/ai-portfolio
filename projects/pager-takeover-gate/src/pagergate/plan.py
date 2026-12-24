"""Which services the rotation can take, given who is in it and how much it may cost them."""
from dataclasses import dataclass
from itertools import combinations

MIN_ROTATION = 4  # on call one week in four at most
MONTH = 365 / 12


@dataclass
class Roster:
    sre: int
    borrowed: int
    hours: float
    nights_per_month: float
    goal: str  # "hours" or "tier"

    @property
    def people(self) -> int:
        return self.sre + self.borrowed


def _cost(group):
    return round(sum(s["hours"] for s in group), 2), len(set().union(*(s["nights"] for s in group)))


def choose(services: list[dict], roster: Roster, days: float) -> dict:
    """The plan of today, and for each service that is not ready what the plan would be if only it were repaired."""
    today = _choose(services, roster, days)
    today["next"] = []
    for s in services:
        if not s["ready"]:
            then = _choose([*(x for x in services if x is not s), s | {"ready": True}], roster, days)
            if s["name"] in then["take"]:
                today["next"].append({"name": s["name"], "tier": s["tier"], "hours": then["hours"],
                                      "waits": [n for n in today["take"] if n not in then["take"]]})
    today["next"].sort(key=lambda n: (n["tier"] if roster.goal == "tier" else 0, -n["hours"]))
    return today


def _choose(services: list[dict], roster: Roster, days: float) -> dict:
    """Every combination is tried: with a dozen services that is instant, and the answer is exact."""
    allowed = round(roster.people * roster.nights_per_month * days / MONTH)
    ready = [s for s in services if s["ready"]]
    round_the_clock = roster.people >= MIN_ROTATION
    left, open_ = {}, []
    for s in ready:
        if s["tier"] < 3 and not round_the_clock:
            left[s["name"]] = (f"It needs someone day and night. With {roster.people} people each is on call "
                               f"{_turn(roster.people)}, and the limit is 1 week in {MIN_ROTATION}.")
        elif not roster.people:
            left[s["name"]] = "Nobody is in the rotation."
        else:
            open_.append(s)

    def fits(group):
        hours, nights = _cost(group)
        return hours <= roster.hours and nights <= allowed

    def worth(group):
        hours, nights = _cost(group)
        tiers = tuple(sum(s["tier"] == t for s in group) for t in (1, 2, 3))
        return (tiers, hours, -nights) if roster.goal == "tier" else (hours, tiers, -nights)

    options = [g for n in range(len(open_) + 1) for g in combinations(open_, n) if fits(g)]
    best = max(options, key=worth, default=())
    hours, nights = _cost(best)
    for s in open_:
        if s in best:
            continue
        h, n = _cost([*best, s])
        why = []
        if h > roster.hours:
            why.append(f"its {s['hours']:g} h a week would make {h:g} h, and SRE has {roster.hours:g} h")
        if n > allowed:
            why.append(f"people would be woken on {n} nights, and {allowed} are allowed")
        left[s["name"]] = "Ready, but no room next to the others: " + "; ".join(why) + "."
    return {"take": [s["name"] for s in best], "left": left, "hours": hours, "nights": nights,
            "allowed_nights": allowed, "people": roster.people, "round_the_clock": round_the_clock}


def _turn(people):
    return "every week" if people <= 1 else f"1 week in {people}"
