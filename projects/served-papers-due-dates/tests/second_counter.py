"""A second way to the same dates, for checking the hand-written answers. It imports nothing from the app:
holidays come from the rules in 5 U.S.C. 6103 and not from the app's list, and it walks one day at a time."""

from datetime import date, timedelta

ONE = timedelta(days=1)


def _nth(year, month, weekday, n):
    day, seen = date(year, month, 1), 0
    while True:
        if day.weekday() == weekday:
            seen += 1
            if seen == n:
                return day
        day += ONE


def _observed(day):
    return day - ONE if day.weekday() == 5 else day + ONE if day.weekday() == 6 else day


def holidays(year):
    last_monday_may = max(d for d in (date(year, 5, n) for n in range(1, 32)) if d.weekday() == 0)
    fixed = [date(year, 1, 1), date(year, 6, 19), date(year, 7, 4), date(year, 11, 11), date(year, 12, 25),
             date(year + 1, 1, 1)]
    return {_observed(d) for d in fixed} | {
        _nth(year, 1, 0, 3), _nth(year, 2, 0, 3), last_monday_may, _nth(year, 9, 0, 1), _nth(year, 10, 0, 2),
        _nth(year, 11, 3, 4)}


STATE = {"MA": {date(2027, 4, 19)}, "OH": set()}


def walk(start, days, forward, mail=False, court="OH"):
    step = ONE if forward else -ONE
    day, left = start, days
    while left:
        day += step
        left -= 1
    closed = holidays(day.year) | (STATE[court] if forward else set())
    while day.weekday() > 4 or day in closed:
        day += step
    if mail:
        for _ in range(3):
            day += ONE
        while day.weekday() > 4 or day in closed:
            day += ONE
    return day
