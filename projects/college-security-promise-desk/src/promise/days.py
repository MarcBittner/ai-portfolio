"""Working days of the four weeks, and a day-by-day timetable for one person."""
from dataclasses import dataclass
from datetime import date, timedelta

WEEKS = 4
DAYS = WEEKS * 5
EPS = 1e-4


@dataclass(frozen=True)
class Calendar:
    starts_on: date

    def end(self, d: date) -> int:
        """How many working days have passed when `d` is over. A weekend counts as the Friday before."""
        n = (d - self.starts_on).days
        return min(n // 7 * 5 + min(n % 7 + 1, 5), DAYS)

    def begin(self, d: date | None) -> int:
        """Index of the first working day on or after `d`."""
        if d is None or d <= self.starts_on:
            return 0
        n = (d - self.starts_on).days
        return n // 7 * 5 + min(n % 7, 5)

    def day(self, index: int) -> date:
        return self.starts_on + timedelta(days=index // 5 * 7 + index % 5)

    @property
    def last(self) -> date:
        return self.day(DAYS - 1)

    @staticmethod
    def between(a: date, b: date) -> int:
        """Working days after `a`, up to and including `b`."""
        return sum((a + timedelta(days=n)).weekday() < 5 for n in range(1, (b - a).days + 1))

    @staticmethod
    def back(d: date, working_days: int) -> date:
        while working_days > 0 or d.weekday() > 4:
            d -= timedelta(days=1)
            if d.weekday() < 5:
                working_days -= 1
        return d


@dataclass
class Timetable:
    fits: bool
    finish: dict[str, int]
    hours: dict[tuple[str, int], float]


def timetable(calendar: Calendar, week_hours: list[float], jobs: list[tuple]) -> Timetable:
    """Give each day to the open job with the earliest date. If this order misses a date, every order does.

    A job is (id, hours, first day index, date it must be done by).
    """
    left = {j[0]: j[1] for j in jobs}
    order = sorted((calendar.end(by), start, id) for id, _, start, by in jobs)
    finish, used = {}, {}
    for day in range(DAYS):
        room = week_hours[day // 5] / 5
        for _, start, id in order:
            if start > day or id in finish or room <= EPS / 10:
                continue
            take = min(room, left[id])
            room -= take
            left[id] -= take
            used[id, day] = take
            if left[id] <= EPS:
                finish[id] = day
    return Timetable(all(finish.get(id, DAYS) < by for by, _, id in order), finish, used)
