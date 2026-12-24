"""The terms a review is judged by. Every number on the screen comes from here or from the reader's files."""
from calendar import monthrange
from datetime import UTC, date, datetime, time, timedelta
from functools import cached_property
from itertools import pairwise
from typing import Literal
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Priority = Literal["P1", "P2", "P3", "P4"]
MONTH = r"^20\d\d-(0[1-9]|1[0-2])$"
Minutes = Field(gt=0, le=100_000)
Percent = Field(ge=0, le=100)
Money = Field(ge=0, le=1_000_000)


class Calendar:
    """Minutes that count: support hours on support days, or every minute for around-the-clock targets."""

    def __init__(self, tz: str, days: list[int], start: time, end: time, holidays: list[date]):
        self.tz = ZoneInfo(tz)
        self.days, self.start, self.end, self.holidays = set(days), start, end, set(holidays)
        self._open: dict[date, tuple[datetime, datetime] | None] = {}
        # Trying each point of a long ticket on its own asks for the same stretches again and again.
        self._counted: dict[tuple[datetime, datetime], int] = {}
        self._shown: dict[datetime, str] = {}

    def _window(self, day: date) -> tuple[datetime, datetime] | None:
        if day not in self._open:
            works = day.weekday() in self.days and day not in self.holidays
            self._open[day] = tuple(
                datetime.combine(day, t, self.tz).astimezone(UTC) for t in (self.start, self.end)) if works else None
        return self._open[day]

    def _windows(self, a: datetime, b: datetime):
        day, last = a.astimezone(self.tz).date(), b.astimezone(self.tz).date()
        while day <= last:
            w = self._window(day)
            if w and w[1] > a and w[0] < b:
                yield max(w[0], a), min(w[1], b)
            day += timedelta(days=1)

    def minutes(self, a: datetime, b: datetime, always: bool = False) -> int:
        # In UTC, because subtracting two local times ignores the hour that a clock change adds or removes.
        a, b = a.astimezone(UTC), b.astimezone(UTC)
        if b <= a:
            return 0
        if always:
            return int((b - a).total_seconds() // 60)
        if (a, b) not in self._counted:
            self._counted[a, b] = sum(int((y - x).total_seconds() // 60) for x, y in self._windows(a, b))
        return self._counted[a, b]

    def advance(self, a: datetime, minutes: int, always: bool = False) -> datetime:
        """The moment `minutes` counted minutes after `a`."""
        a = a.astimezone(UTC)
        if always:
            return a + timedelta(minutes=minutes)
        for x, y in self._windows(a, a + timedelta(days=1100)):
            size = int((y - x).total_seconds() // 60)
            if minutes <= size:
                return x + timedelta(minutes=minutes)
            minutes -= size
        raise ValueError("no support hours left in the next three years")

    def local(self, text: str) -> datetime:
        at = datetime.fromisoformat(text.strip())
        return (at if at.tzinfo else at.replace(tzinfo=self.tz)).astimezone(UTC)

    def show(self, at: datetime) -> str:
        if at not in self._shown:
            t = at.astimezone(self.tz)
            self._shown[at] = f"{t:%a} {t.day} {t:%b %H:%M}"
        return self._shown[at]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Target(Strict):
    response: int = Minutes
    resolution: int = Minutes
    around_the_clock: bool = False


class Tier(Strict):
    below: float = Percent
    credit: float = Percent


class Rates(Strict):
    user: float = Money
    device: float = Money
    hour: float = Money
    fixed: dict[str, float] = {}

    @field_validator("fixed")
    @classmethod
    def positive(cls, v):
        if any(not 0 <= x <= 1_000_000 for x in v.values()):
            raise ValueError("fixed fees must be between 0 and 1,000,000")
        return v


class Month(Strict):
    month: str = Field(pattern=MONTH)
    rate: float = Percent


class Contract(Strict):
    provider: str = Field(min_length=1, max_length=80)
    timezone: str
    support_days: list[int] = Field(min_length=1, max_length=7)
    support_start: time
    support_end: time
    holidays: list[date] = Field(max_length=100)
    targets: dict[Priority, Target]
    sla_target: float = Percent
    credit_tiers: list[Tier] = Field(max_length=10)
    question_grace: int = Field(ge=0, le=1440)
    reopen_days: int = Field(ge=0, le=90)
    rates: Rates
    work_orders: dict[str, float] = {}
    dispute_days: int = Field(ge=0, le=365)
    misses_for_exit: int = Field(ge=1, le=24)
    window_months: int = Field(ge=1, le=24)
    history: list[Month] = Field(max_length=60)
    renewal_date: date
    notice_days: int = Field(ge=0, le=720)
    exit_fee_percent: float = Percent
    renewal_months: int = Field(ge=0, le=60)

    @model_validator(mode="after")
    def consistent(self):
        try:
            ZoneInfo(self.timezone)
        except (OSError, ValueError, KeyError):
            raise ValueError(f"unknown time zone {self.timezone}") from None
        if self.support_start.tzinfo or self.support_end.tzinfo:
            raise ValueError("write support hours without a zone, such as 08:00; the timezone field sets it")
        if self.support_start >= self.support_end:
            raise ValueError("support hours must start before they end")
        if any(d not in range(7) for d in self.support_days):
            raise ValueError("support days run from 0 (Monday) to 6 (Sunday)")
        if set(self.targets) != {"P1", "P2", "P3", "P4"}:
            raise ValueError("targets are needed for P1, P2, P3 and P4")
        tiers = sorted(self.credit_tiers, key=lambda t: -t.below)
        if any(b.credit < a.credit or b.below == a.below for a, b in pairwise(tiers)):
            raise ValueError("a lower service level must not earn a smaller credit")
        self.credit_tiers = tiers
        if any(not 0 <= h <= 100_000 for h in self.work_orders.values()):
            raise ValueError("work order hours must be between 0 and 100,000")
        if len({h.month for h in self.history}) != len(self.history):
            raise ValueError("a month appears twice in the history")
        return self

    def calendar(self) -> Calendar:
        return Calendar(self.timezone, self.support_days, self.support_start, self.support_end, self.holidays)


class Review(Strict):
    period: str = Field(pattern=MONTH)
    today: date
    invoice_number: str = Field(min_length=1, max_length=40)
    invoice_date: date

    @cached_property
    def first(self) -> date:
        return date(int(self.period[:4]), int(self.period[5:]), 1)

    @cached_property
    def last(self) -> date:
        return self.first.replace(day=monthrange(self.first.year, self.first.month)[1])

    @model_validator(mode="after")
    def in_order(self):
        if self.today <= self.last:
            raise ValueError("the review date must be after the month under review")
        if self.today < self.invoice_date:
            raise ValueError("the review date must not be before the invoice date")
        if self.today > self.last + timedelta(days=366):
            raise ValueError("the review date must be within a year of the month under review")
        return self
