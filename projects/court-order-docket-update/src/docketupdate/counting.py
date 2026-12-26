"""Counting days the way Federal Rule of Civil Procedure 6 asks for."""
import datetime as dt
from dataclasses import dataclass, field
from datetime import date, timedelta
from functools import lru_cache


def show(d: date) -> str:
    return f"{d:%a}, {d:%b} {d.day}, {d.year}"


def _nth(year: int, month: int, weekday: int, n: int) -> date:
    first = date(year, month, 1)
    return first + timedelta(days=(weekday - first.weekday()) % 7 + 7 * (n - 1))


@lru_cache(maxsize=256)
def holidays(year: int) -> dict[date, str]:
    memorial = date(year, 5, 31)
    memorial -= timedelta(days=memorial.weekday())
    out = {
        _nth(year, 1, 0, 3): "Martin Luther King Jr. Day", _nth(year, 2, 0, 3): "Washington's Birthday",
        memorial: "Memorial Day", _nth(year, 9, 0, 1): "Labor Day", _nth(year, 10, 0, 2): "Columbus Day",
        _nth(year, 11, 3, 4): "Thanksgiving Day",
    }
    for d, name in ((date(year, 1, 1), "New Year's Day"), (date(year, 6, 19), "Juneteenth"),
                    (date(year, 7, 4), "Independence Day"), (date(year, 11, 11), "Veterans Day"),
                    (date(year, 12, 25), "Christmas Day")):
        out[d] = name
        if d.weekday() == 6:
            out[d + timedelta(days=1)] = f"{name}, observed"
    return out


def _friday_before_holiday(d: date) -> str | None:
    """Offices close on the Friday before a Saturday holiday, but the rule does not clearly make it a legal holiday."""
    if d.weekday() != 4:
        return None
    nxt = d + timedelta(days=1)
    return next((n for h, n in holidays(nxt.year).items() if h == nxt), None)


def closed(d: date, direction: str = "after") -> str | None:
    """Why a deadline cannot end on this day, or None. Doubtful days only ever make a deadline earlier."""
    name = holidays(d.year).get(d)
    if name:
        return name
    if d.weekday() >= 5:
        return f"{d:%A}"
    if direction == "before" and (n := _friday_before_holiday(d)):
        return f"the Friday observed for {n}"
    return None


@dataclass
class Count:
    date: dt.date
    steps: list[str] = field(default_factory=list)


def _roll(d: date, direction: str, steps: list[str]) -> date:
    start, reasons = d, []
    step = timedelta(days=1 if direction == "after" else -1)
    while why := closed(d, direction):
        reasons.append(why)
        d += step
    if reasons:
        rule, way = ("6(a)(1)(C)", "forward") if direction == "after" else ("6(a)(5)", "back")
        steps.append(f"{show(start)} is {reasons[0]}. Rule {rule} keeps counting {way} to the next open day: {show(d)}.")
    elif direction == "after" and (n := _friday_before_holiday(d)):
        steps.append(f"{show(d)} is the day before {n}. Offices may close, but the earlier date is kept.")
    return d


def count(start: date, days: int, direction: str = "after", *, mail: bool = False) -> Count:
    sign = 1 if direction == "after" else -1
    raw = start + timedelta(days=sign * days)
    steps = [f"{days} days {direction} {show(start)} is {show(raw)}."]
    end = _roll(raw, direction, steps)
    if mail:
        added = end + timedelta(days=3)
        steps.append(f"Served by mail: Rule 6(d) adds 3 days to the end, {show(added)}.")
        end = _roll(added, direction, steps)
    return Count(end, steps)
