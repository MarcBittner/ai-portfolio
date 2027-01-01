"""When does a job start next? Reads the Quartz expressions that the Jobs API uses."""

from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from functools import lru_cache
from zoneinfo import ZoneInfo

MONTHS = "JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split()
DAYS = "SUN MON TUE WED THU FRI SAT".split()
HORIZON_DAYS = 400
DAY = timedelta(days=1)


class CannotRead(ValueError):
    pass


def _number(text: str, names: list[str]) -> int:
    if text.upper() in names:
        return names.index(text.upper()) + 1
    if text.isascii() and text.isdigit() and len(text) <= 4:
        return int(text)
    raise CannotRead(text)


def _field(text: str, low: int, high: int, names: tuple[str, ...] = ()) -> frozenset[int]:
    out: set[int] = set()
    for part in text.split(","):
        span, slash, step_text = part.partition("/")
        step = _number(step_text, []) if slash else 1
        if span in ("*", "?"):
            a, b = low, high
        elif "-" in span:
            first, _, last = span.partition("-")
            a, b = _number(first, list(names)), _number(last, list(names))
        else:
            a = _number(span, list(names))
            b = high if slash else a
        if step < 1 or not (low <= a <= high and low <= b <= high):
            raise CannotRead(text)
        reach = b if a <= b else b + high - low + 1  # FRI-MON runs over the end of the week
        out |= {(n - low) % (high - low + 1) + low for n in range(a, reach + 1, step)}
    return frozenset(out)


@dataclass(frozen=True)
class Quartz:
    seconds: frozenset[int]
    minutes: frozenset[int]
    hours: frozenset[int]
    days: frozenset[int]
    months: frozenset[int]
    weekdays: frozenset[int]
    years: frozenset[int]
    zone: ZoneInfo

    def on(self, day: date) -> bool:
        weekday = day.isoweekday() % 7 + 1
        return day.month in self.months and day.day in self.days and weekday in self.weekdays and day.year in self.years

    def starts(self, after: datetime, until: datetime) -> Iterator[datetime]:
        """Each start later than `after` and not later than `until`, in UTC."""
        day, last = after.astimezone(self.zone).date(), until.astimezone(self.zone).date()
        while day <= last:
            if self.on(day):
                found = set()
                for hour in self.hours:
                    for minute in self.minutes:
                        local = datetime(day.year, day.month, day.day, hour, minute, min(self.seconds), 0, self.zone)
                        at = local.astimezone(UTC)
                        # A clock time that the change to summer time skips does not come back as itself.
                        if at.astimezone(self.zone).replace(tzinfo=None) == local.replace(tzinfo=None):
                            found.add(at)
                yield from (t for t in sorted(found) if after < t <= until)
            day += DAY


@lru_cache(maxsize=512)
def read_quartz(expression: str, timezone: str) -> Quartz:
    parts = expression.split() if len(expression) < 200 else []
    if len(parts) not in (6, 7):
        raise CannotRead(expression)
    if parts[3] != "?" and parts[5] != "?" and parts[3] != "*" and parts[5] != "*":
        raise CannotRead("a day of the month together with a day of the week")
    try:
        zone = ZoneInfo(timezone)
    except (ValueError, OSError, KeyError) as e:
        raise CannotRead(timezone) from e
    return Quartz(
        _field(parts[0], 0, 59),
        _field(parts[1], 0, 59),
        _field(parts[2], 0, 23),
        _field(parts[3], 1, 31),
        _field(parts[4], 1, 12, tuple(MONTHS)),
        _field(parts[5], 1, 7, tuple(DAYS)),
        _field(parts[6], 1970, 2199) if len(parts) == 7 else frozenset(range(1970, 2200)),
        zone,
    )


@dataclass(frozen=True)
class Timing:
    paused: bool
    first: datetime | None  # the first start after the apply, when it can be worked out
    in_a_day: int | None
    words: str


def _paused(box: dict) -> bool:
    return box.get("pause_status") == "PAUSED"


def timing(settings: dict, apply_at: datetime) -> Timing:
    for name, words in (("continuous", "Runs all the time"), ("trigger", "Starts when its trigger fires")):
        box = settings.get(name)
        if isinstance(box, dict):
            return Timing(_paused(box), None, None, words)
    box = settings.get("schedule")
    if not isinstance(box, dict):
        return Timing(False, None, None, "Started by hand or by another system")
    try:
        quartz = read_quartz(str(box.get("quartz_cron_expression", "")), str(box.get("timezone_id", "")))
    except CannotRead:
        return Timing(_paused(box), None, None, "Has a schedule that this check cannot read")
    first = next(quartz.starts(apply_at, apply_at + HORIZON_DAYS * DAY), None)
    count = sum(1 for _ in quartz.starts(apply_at, apply_at + DAY))
    words = "On a schedule" if first else f"No start in the next {HORIZON_DAYS} days"
    return Timing(_paused(box), first, count, words)
