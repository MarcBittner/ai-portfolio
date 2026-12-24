"""Working days are Monday to Friday. Public holidays are not known here."""
from datetime import date, timedelta

DAY = timedelta(days=1)
CUTOFF_DAYS = 5


def add_days(day: date, n: int) -> date:
    step = DAY if n >= 0 else -DAY
    while n:
        day += step
        if day.weekday() < 5:
            n -= 1 if step == DAY else -1
    return day


def _payday(year: int, month: int, middle: bool) -> date:
    day = date(year, month, 15) if middle else date(year + month // 12, month % 12 + 1, 1) - DAY
    while day.weekday() > 4:
        day -= DAY
    return day


def payroll_cutoff(payday: date) -> date:
    return add_days(payday, -CUTOFF_DAYS)


def first_payday(start: date, enrolled: date) -> date:
    """The first payday on or after the start whose cutoff the enrolment still meets."""
    year, month, middle = min(start, enrolled).year, min(start, enrolled).month, True
    while True:
        day = _payday(year, month, middle)
        if day >= start and payroll_cutoff(day) >= enrolled:
            return day
        if not middle:
            year, month = year + month // 12, month % 12 + 1
        middle = not middle


def monday_on_or_after(day: date) -> date:
    return day + timedelta(days=-day.weekday() % 7)
