"""Five business days, the way a federal calendar counts them."""

from __future__ import annotations

from datetime import date, timedelta

MONTHS = ["Jan.", "Feb.", "March", "April", "May", "June",
          "July", "Aug.", "Sept.", "Oct.", "Nov.", "Dec."]


def short(d: date) -> str:
    return f"{MONTHS[d.month - 1]} {d.day}"


def _nth(year: int, month: int, weekday: int, n: int) -> date:
    first = date(year, month, 1)
    return first + timedelta(days=(weekday - first.weekday()) % 7 + 7 * (n - 1))


def _named(year: int) -> dict[date, str]:
    last_may = date(year, 5, 31)
    fixed = {
        date(year, 1, 1): "New Year's Day",
        date(year, 6, 19): "Juneteenth",
        date(year, 7, 4): "Independence Day",
        date(year, 11, 11): "Veterans Day",
        date(year, 12, 25): "Christmas Day",
    }
    out = {}
    for d, name in fixed.items():
        shift = {5: -1, 6: 1}.get(d.weekday(), 0)
        out[d + timedelta(days=shift)] = name
    out |= {
        _nth(year, 1, 0, 3): "Martin Luther King Jr. Day",
        _nth(year, 2, 0, 3): "Washington's Birthday",
        last_may - timedelta(days=last_may.weekday()): "Memorial Day",
        _nth(year, 9, 0, 1): "Labor Day",
        _nth(year, 10, 0, 2): "Columbus Day",
        _nth(year, 11, 3, 4): "Thanksgiving Day",
    }
    return out


def holidays(year: int) -> dict[date, str]:
    # Jan. 1 on a Saturday is observed on Dec. 31 of the year before.
    found = _named(year) | _named(year + 1)
    return {d: name for d, name in found.items() if d.year == year}


def is_business_day(d: date) -> bool:
    return d.weekday() < 5 and d not in holidays(d.year)


def add_business_days(start: date, days: int) -> date:
    d = start
    while days:
        d += timedelta(days=1)
        days -= is_business_day(d)
    return d


def skipped(start: date, end: date) -> list[str]:
    span = (start + timedelta(days=i) for i in range(1, (end - start).days + 1))
    return [f"{holidays(d.year)[d]}, {short(d)}" for d in span
            if d.weekday() < 5 and d in holidays(d.year)]


def days_left(today: date, due: date) -> int:
    """Business days from today to the due date. Negative when it has passed."""
    lo, hi = sorted((today, due))
    count = sum(is_business_day(lo + timedelta(days=i)) for i in range(1, (hi - lo).days + 1))
    return count if due >= today else -max(count, 1)
