"""Working days (Monday to Friday, no holidays) counted from the made-up Monday of the story."""

from datetime import date, timedelta

TODAY = date(2027, 1, 4)


def to_date(number):
    weeks, rest = divmod(number, 5)
    return TODAY + timedelta(weeks=weeks, days=rest)


def to_number(day):
    weeks, rest = divmod((day - TODAY).days, 7)
    return weeks * 5 + min(rest, 5)


def show(number):
    day = to_date(number)
    return f"{day:%a} {day.day} {day:%b}"
