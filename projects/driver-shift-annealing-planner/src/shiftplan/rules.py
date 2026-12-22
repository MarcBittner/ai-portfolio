from itertools import pairwise

from .scenario import DAYS, SLOTS, Scenario

Roster = set[tuple[int, str]]


def violations(s: Scenario, roster: Roster) -> dict[str, int]:
    out = {"unfilled": 0, "overstaffed": 0, "two_shifts_in_a_day": 0, "no_rest": 0, "outside_hours": 0}
    for slot in SLOTS:
        have = sum(1 for _, t in roster if t == slot)
        out["unfilled"] += max(0, s.demand[slot] - have)
        out["overstaffed"] += max(0, have - s.demand[slot])
    for i, d in enumerate(s.drivers):
        worked = {t for j, t in roster if j == i}
        out["two_shifts_in_a_day"] += sum(1 for day in DAYS if {f"{day}-AM", f"{day}-PM"} <= worked)
        if s.rest_rule:
            out["no_rest"] += sum(1 for a, b in pairwise(DAYS) if f"{a}-PM" in worked and f"{b}-AM" in worked)
        out["outside_hours"] += max(0, d.min_shifts - len(worked)) + max(0, len(worked) - d.max_shifts)
    return out


def against_preference(s: Scenario, roster: Roster) -> int:
    return sum(1 for i, slot in roster if s.drivers[i].prefers not in ("either", slot[4:]))


def score(s: Scenario, roster: Roster) -> dict:
    broken = violations(s, roster)
    return {
        "violations": broken,
        "broken": sum(broken.values()),
        "against_preference": against_preference(s, roster),
        "roster": sorted([s.drivers[i].name, slot] for i, slot in roster),
    }


def by_hand(s: Scenario) -> Roster:
    """Fill shifts in week order with the first driver allowed to take each one."""
    roster: Roster = set()
    available = set(s.available())
    for slot in SLOTS:
        day = slot[:3]
        previous = DAYS[DAYS.index(day) - 1] if day != DAYS[0] else None
        filled = 0
        for i, d in enumerate(s.drivers):
            if filled == s.demand[slot]:
                break
            worked = {t for j, t in roster if j == i}
            if (i, slot) not in available or len(worked) >= d.max_shifts:
                continue
            if any(t.startswith(day) for t in worked):
                continue
            if s.rest_rule and slot.endswith("AM") and f"{previous}-PM" in worked:
                continue
            roster.add((i, slot))
            filled += 1
    return roster
