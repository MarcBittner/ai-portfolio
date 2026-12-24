"""Working days as numbers: 0 is the first working day of the plan, negative numbers are before it."""

from bisect import bisect_right
from datetime import date, timedelta


class Workdays:
    def __init__(self, start: date, weeks: int, holidays: list[date]):
        off = set(holidays)
        first = start - timedelta(days=1200)
        every = [first + timedelta(days=n) for n in range(2600)]
        self._days = [d for d in every if d.weekday() < 5 and d not in off]
        self._zero = bisect_right(self._days, start - timedelta(days=1))
        self.count = self.index(start + timedelta(days=7 * weeks - 1)) + 1

    def index(self, d: date) -> int:
        """The last working day on or before d."""
        return bisect_right(self._days, d) - 1 - self._zero

    def index_from(self, d: date) -> int:
        """The first working day on or after d."""
        return self.index(d - timedelta(days=1)) + 1

    def day(self, index: int) -> date:
        return self._days[index + self._zero]
