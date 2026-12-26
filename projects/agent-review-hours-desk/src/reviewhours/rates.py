"""What the past reviews and the known-bug tests prove, area by area.

Two questions are kept apart. How often the work itself has a defect belongs to the area and outlives an agent. How often the
agent misses one belongs to one version of the agent and starts again with the next.
"""
from dataclasses import dataclass, field
from datetime import date, timedelta

from .tables import Review, TestRow

SETTLED = timedelta(days=28)
QUICK = 0.5


def rate(hits: float, total: float) -> float:
    """Adds one hit and one miss, so that no record is a half and a short one cannot look perfect."""
    return (hits + 1) / (total + 2)


def misses_after_pass(defects: float, missed: float) -> float:
    """Of the changes the agent lets pass, the share that still hides a defect."""
    return defects * missed / (1 - defects + defects * missed)


@dataclass
class Evidence:
    stories: dict[str, int] = field(default_factory=dict)
    defects: dict[str, int] = field(default_factory=dict)
    caught: dict[str, int] = field(default_factory=dict)
    missed: dict[str, int] = field(default_factory=dict)
    false_alarms: dict[str, int] = field(default_factory=dict)
    tested: dict[str, int] = field(default_factory=dict)
    flags_right: int = 0
    flags_wrong: int = 0
    full_caught: int = 0
    full_missed: int = 0
    quick_caught: int = 0
    quick_missed: int = 0
    full_pace: float = 1.0  # share of the planned time these reviews took on average
    quick_pace: float = 0.25
    young: int = 0

    def defect_rate(self, area: str) -> float:
        return rate(self.defects[area], self.stories[area])

    def miss_rate(self, area: str) -> float:
        return rate(self.missed[area], self.missed[area] + self.caught[area])

    def hidden(self, area: str) -> float:
        return misses_after_pass(self.defect_rate(area), self.miss_rate(area))

    def flag_right(self) -> float:
        return rate(self.flags_right, self.flags_right + self.flags_wrong)

    def catch_rate(self, quick: bool) -> float:
        hits, misses = (self.quick_caught, self.quick_missed) if quick else (self.full_caught, self.full_missed)
        return rate(hits, hits + misses)

    def catch_at(self, pace: float) -> float:
        """The catch rate at another pace, on a straight line between the hurried record and the full one."""
        slow, fast = self.catch_rate(quick=False), self.catch_rate(quick=True)
        way = (pace - self.quick_pace) / (self.full_pace - self.quick_pace)
        return fast + (slow - fast) * min(1.0, max(0.0, way))


def evidence(reviews: list[Review], tests: list[TestRow], areas: list[str], version: str, today: date) -> Evidence:
    e = Evidence(*({a: 0 for a in areas} for _ in range(6)))
    paces: dict[str, list[float]] = {"quick": [], "full": []}
    for r in reviews:
        if today - r.shipped < SETTLED:
            e.young += 1
            continue
        e.stories[r.area] += 1
        e.defects[r.area] += r.defect
        if r.version == version:
            if r.agent == "flag":
                e.flags_right += r.defect
                e.flags_wrong += not r.defect
            if r.defect:
                (e.caught if r.agent == "flag" else e.missed)[r.area] += 1
        if r.defect and r.agent == "pass" and r.person != "none":
            quick, found = r.minutes < QUICK * r.planned, r.person == "send back"
            kind = "quick" if quick else "full"
            name = f"{kind}_{'caught' if found else 'missed'}"
            setattr(e, name, getattr(e, name) + 1)
            paces[kind].append(min(1.0, r.minutes / r.planned))
    if paces["quick"]:
        e.quick_pace = sum(paces["quick"]) / len(paces["quick"])
    if paces["full"]:
        e.full_pace = sum(paces["full"]) / len(paces["full"])
    for t in tests:
        if t.version == version:
            e.caught[t.area] += t.caught
            e.missed[t.area] += t.missed
            e.false_alarms[t.area] += t.false_alarms
            e.tested[t.area] += t.caught + t.missed
    return e


def needed_catches(e: Evidence, area: str, cost: float, limit: float, most: int = 200) -> int | None:
    """How many more known bugs in a row the agent must catch before its word is enough here."""
    for n in range(most + 1):
        miss = rate(e.missed[area], e.missed[area] + e.caught[area] + n)
        if misses_after_pass(e.defect_rate(area), miss) * cost <= limit:
            return n
    return None
