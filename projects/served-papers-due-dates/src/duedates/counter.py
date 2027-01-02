"""Counting a period as Rule 6(a) and (d) of the Federal Rules of Civil Procedure say. Pure: no clock, no files."""

from dataclasses import dataclass
from datetime import date, timedelta

RULE_6 = "https://www.law.cornell.edu/rules/frcp/rule_6"
THREE_MORE_DAYS = ("mail", "clerk", "courier")
NO_MORE_DAYS = ("email", "hand")


@dataclass(frozen=True)
class Count:
    start: date
    days: int
    direction: str
    end_of_count: date
    rolled: date
    added: date | None
    result: date
    skipped: tuple[date, ...]


def count(start: date, days: int, direction: str, federal: set[date], state: set[date] = frozenset(),
          three_more: bool = False) -> Count:
    """The start day is left out and every day counts. The end moves on, in the direction of counting,
    off weekends and holidays. Three days for some ways of delivery come after that (Rule 6(d))."""
    if direction not in ("forward", "backward") or days < 0:
        raise ValueError("a period runs forward or backward for zero or more days")
    if three_more and direction == "backward":
        raise ValueError("days for delivery are added to periods counted forward only")
    step = timedelta(days=1 if direction == "forward" else -1)
    # A state holiday closes a period only when the period is measured after an event (Rule 6(a)(6)(C)).
    closed = set(federal) | (set(state) if direction == "forward" else set())
    skipped: list[date] = []

    def roll(day: date) -> date:
        while day.weekday() >= 5 or day in closed:
            skipped.append(day)
            day += step
        return day

    end = start + step * days
    rolled = roll(end)
    added = rolled + timedelta(days=3) if three_more else None
    result = roll(added) if added else rolled
    return Count(start, days, direction, end, rolled, added, result, tuple(skipped))
