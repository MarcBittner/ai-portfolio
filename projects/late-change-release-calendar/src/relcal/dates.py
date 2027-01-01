"""Working days, change windows, freezes and real hours in America/New_York."""

from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

ZONE = ZoneInfo("America/New_York")
HORIZON = 400


def is_workday(day, holidays):
    return day.weekday() < 5 and day not in holidays


def workday_on_or_after(day, holidays):
    while not is_workday(day, holidays):
        day += timedelta(days=1)
    return day


def workday_before(day, holidays, count=1):
    while count:
        day -= timedelta(days=1)
        if is_workday(day, holidays):
            count -= 1
    return day


def add_workdays(start, count, holidays):
    """The last of `count` working days beginning with `start`."""
    day = start
    for _ in range(count - 1):
        day = workday_on_or_after(day + timedelta(days=1), holidays)
    return day


def month_end_days(year, month, holidays):
    day = date(year + month // 12, month % 12 + 1, 1)
    return [workday_before(day, holidays, n) for n in (1, 2, 3)]


def freeze_on(client, day, holidays):
    """The freeze covering `day` as (first, last), or None."""
    for first, last in client.freezes:
        if first <= day <= last:
            return first, last
    if client.month_end_freeze:
        last_days = month_end_days(day.year, day.month, holidays)
        if min(last_days) <= day:
            return min(last_days), max(last_days)
    return None


def in_window(client, day):
    return day.weekday() == client.weekday and (client.nth is None or (day.day - 1) // 7 + 1 == client.nth)


def night_allowed(client, day, holidays):
    return in_window(client, day) and day not in holidays and freeze_on(client, day, holidays) is None


def next_night(client, day, holidays):
    for offset in range(HORIZON):
        candidate = day + timedelta(days=offset)
        if night_allowed(client, candidate, holidays):
            return candidate
    return None


def night_hours(client, day):
    """Hours that really pass in the window: one fewer on the night the clock jumps forward."""
    start = datetime.combine(day, time(client.start_hour), ZONE)
    end_day = day + timedelta(days=1) if client.end_hour <= client.start_hour else day
    end = datetime.combine(end_day, time(client.end_hour), ZONE)
    # Subtracting two times of one zone ignores the clock change, so go through UTC.
    return (end.astimezone(UTC) - start.astimezone(UTC)).total_seconds() / 3600


def short(day):
    return f"{day:%a} {day:%b} {day.day}"


def span(first, last):
    if first == last:
        return short(first)
    return f"{first:%b} {first.day} to {last:%b} {last.day}"
