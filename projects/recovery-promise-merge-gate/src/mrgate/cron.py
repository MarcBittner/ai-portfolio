"""The longest gap between two runs of an AWS Backup schedule, by listing the runs of two years."""

import datetime as dt
import re
from itertools import pairwise

DAYS = {"SUN": 1, "MON": 2, "TUE": 3, "WED": 4, "THU": 5, "FRI": 6, "SAT": 7}
MONTH_NAMES = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
MONTHS = {name: number for number, name in enumerate(MONTH_NAMES, start=1)}


def _field(text: str, low: int, high: int, names: dict[str, int] | None = None) -> set[int] | None:
    values: set[int] = set()

    def number(part: str) -> int | None:
        if names and part.upper() in names:
            return names[part.upper()]
        return int(part) if part.isascii() and part.isdigit() and len(part) < 5 else None

    for item in text.split(","):
        span, _, step_text = item.partition("/")
        step = number(step_text) if step_text else 1
        if "-" in span:
            first, last = (number(p) for p in span.split("-", 1))
        elif span in ("*", "?"):
            first, last = low, high
        else:
            first = number(span)
            last = high if step_text else first
        if not step or first is None or last is None or first < low or last > high or first > last:
            return None
        values.update(range(first, last + 1, step))
    return values


def longest_gap_minutes(expression: str) -> int | None:
    """None when the schedule cannot be read. The caller must then not call the backup safe."""
    match = re.fullmatch(r"\s*cron\((.+)\)\s*", expression)
    fields = match.group(1).split() if match else []
    if len(fields) != 6 or fields[5] != "*":
        return None
    minutes, hours = _field(fields[0], 0, 59), _field(fields[1], 0, 23)
    days, months = _field(fields[2], 1, 31), _field(fields[3], 1, 12, MONTHS)
    weekdays = _field(fields[4], 1, 7, DAYS)
    if None in (minutes, hours, days, months, weekdays):
        return None
    times = sorted(h * 60 + m for h in hours for m in minutes)
    start = dt.date(2027, 1, 1)  # 2028 is a leap year, so both kinds are covered
    run_days = [
        n
        for n in range(731)
        if (day := start + dt.timedelta(n)).month in months
        and day.day in days
        and day.isoweekday() % 7 + 1 in weekdays
    ]
    if len(run_days) < 2:
        return None
    within = max((b - a for a, b in pairwise(times)), default=0)
    across = max(b - a for a, b in pairwise(run_days)) * 1440 - (times[-1] - times[0])
    return max(within, across)
