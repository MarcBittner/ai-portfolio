from dataclasses import dataclass, field

from .model import Scenario
from .tickets import Log

SHIP_DESK_HOURS = 0.5


def count_visits(log: list[tuple[int, bool]], stopped_days: int, routine_days: int) -> int:
    """Fewest visits that meet every deadline: go on the day the first open ticket falls due and clear all of them."""
    todo = sorted((day + (stopped_days if stopped else routine_days), day) for day, stopped in log)
    visits, last = 0, None
    for due, opened in todo:
        if last is None or opened > last:
            visits, last = visits + 1, due
    return visits


@dataclass
class Need:
    """One office, per week."""
    office: str
    people: int
    onsite: int = 0
    onsite_hours: float = 0
    hands: float = 0
    stopped: float = 0
    visits: float = 0
    partner_visits: float = 0
    walkups: float = 0
    walkup_tickets: int = 0
    walkups_if_seated: float = 0
    ships: float = 0
    categories: dict[str, dict] = field(default_factory=dict)


def needs(s: Scenario, log: Log) -> dict[str, Need]:
    r, per_week = s.rules, (1 + s.rules.growth / 100) / log.weeks
    out = {o.office: Need(o.office, o.people) for o in s.offices}
    hands: dict[str, list[tuple[int, bool]]] = {o: [] for o in out}
    for t in log.tickets:
        n, route = out[t.office], s.route(t.category)
        c = n.categories.setdefault(t.category, {"tickets": 0, "hours": 0.0, "route": route})
        c["tickets"] += 1
        c["hours"] += t.minutes / 60
        n.onsite += 1
        n.onsite_hours += t.minutes / 60 * per_week
        if route == "hands":
            n.hands += t.minutes / 60 * per_week
            n.stopped += t.stopped * per_week
            hands[t.office].append((t.day, t.stopped))
        elif route == "desk":
            n.walkups += t.minutes / 60 * per_week
            n.walkup_tickets += 1
        else:
            n.ships += per_week
    for o, n in out.items():
        n.visits = min(5.0, count_visits(hands[o], r.stopped_days, r.routine_days) * per_week)
        n.partner_visits = min(5.0, count_visits(hands[o], max(r.stopped_days, r.partner_days),
                                                 max(r.routine_days, r.partner_days)) * per_week)
    # Offices without a technician log few walk-ups because nobody is there to tap on the shoulder.
    # The seated offices give the rate a new seat should expect.
    homes = {t.home for t in s.team}
    seated = [n for o, n in out.items() if o in homes]
    rate = sum(n.walkups for n in seated) / sum(n.people for n in seated) if seated else 0
    for o, n in out.items():
        n.walkups_if_seated = n.walkups if o in homes else max(n.walkups, rate * n.people)
    return out
