"""When does a Windows scheduled task run for the first time after a given moment?"""

import calendar
import re
from datetime import datetime, timedelta

MONTHS = {name.upper(): number for number, name in enumerate(calendar.month_abbr) if name}
WEEKDAYS = {name.upper(): number for number, name in enumerate(calendar.day_abbr)}


def parse_date(text: str, order: str) -> datetime | None:
    day_first = ["%d/%m/%Y", "%d.%m.%Y", "%d-%m-%Y"]
    month_first = ["%m/%d/%Y"]
    for date in (day_first + month_first if order == "dmy" else month_first + day_first) + ["%Y-%m-%d"]:
        for time in ("%I:%M:%S %p", "%H:%M:%S"):
            try:
                return datetime.strptime(text.strip(), f"{date} {time}")
            except ValueError:
                continue
    return None


def _number(text: str) -> int:
    found = re.search(r"Every (\d{1,4})", text)
    return max(1, int(found[1])) if found else 1


def first_run(task, after: datetime, order: str) -> datetime | None:
    """None when the schedule is over, or not one this reads."""
    run = parse_date(task.next_run, order)
    if run is None or run > after:
        return run
    repeat = re.match(r"(\d{1,4}) Hour\(s\), (\d{1,4}) Minute\(s\)", task.repeat)
    if repeat and (gap := timedelta(hours=int(repeat[1]), minutes=int(repeat[2]))):
        return run + gap * ((after - run) // gap + 1)
    if task.kind.startswith("daily"):
        gap = timedelta(days=_number(task.days))
        return run + gap * ((after - run) // gap + 1)
    if task.kind.startswith("weekly"):
        days = {WEEKDAYS[d] for d in re.split(r"[,\s]+", task.days.upper()) if d in WEEKDAYS} or {run.weekday()}
        weeks, monday = _number(task.months), run - timedelta(days=run.weekday())
        start = max(0, (after - run).days - 7)
        for offset in range(start, start + 7 * weeks + 15):
            day = run + timedelta(days=offset)
            if day > after and day.weekday() in days and ((day - monday).days // 7) % weeks == 0:
                return day
        return None
    if task.kind.startswith("monthly"):
        wanted = {MONTHS[m] for m in re.split(r"[,\s]+", task.months.upper()) if m in MONTHS}
        day = int(task.days) if task.days.strip().isdigit() and 1 <= int(task.days) <= 31 else run.day
        for offset in range(48):
            year, month = divmod(after.year * 12 + after.month - 1 + offset, 12)
            if (wanted and month + 1 not in wanted) or day > calendar.monthrange(year, month + 1)[1]:
                continue
            candidate = datetime(year, month + 1, day, run.hour, run.minute, run.second)
            if candidate > after:
                return candidate
    return None
