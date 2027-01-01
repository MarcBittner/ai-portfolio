"""Times are seconds since 1970 in UTC. Shown in US Eastern time, worked out here so the
image needs no time zone database."""
from datetime import UTC, datetime, timedelta

HOUR = 3600
DAY = 24 * HOUR


def _nth_sunday(year: int, month: int, nth: int) -> datetime:
    first = datetime(year, month, 1, tzinfo=UTC)
    return first + timedelta(days=(6 - first.weekday()) % 7 + 7 * (nth - 1))


def offset(t: int) -> int:
    year = datetime.fromtimestamp(t, UTC).year
    start = _nth_sunday(year, 3, 2) + timedelta(hours=7)
    end = _nth_sunday(year, 11, 1) + timedelta(hours=6)
    return -4 * HOUR if start.timestamp() <= t < end.timestamp() else -5 * HOUR


def at(year: int, month: int, day: int, hour: int = 0, minute: int = 0, second: int = 0) -> int:
    wall = int(datetime(year, month, day, hour, minute, second, tzinfo=UTC).timestamp())
    return wall - offset(wall - offset(wall))


def local(t: int) -> datetime:
    return datetime.fromtimestamp(t + offset(t), UTC).replace(tzinfo=None)


def words(t: int) -> str:
    d = local(t)
    return f"{d:%A} {d.hour % 12 or 12}:{d:%M} {d:%p}"


def span(seconds: int) -> str:
    minutes = seconds // 60
    if minutes < 1:
        return f"{seconds} second{'' if seconds == 1 else 's'}"
    parts = [(minutes // 60, "hour"), (minutes % 60, "minute")]
    return " ".join(f"{n} {word}{'' if n == 1 else 's'}" for n, word in parts if n)
