from datetime import date as Date
from datetime import timedelta
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

HORIZON = 14
WINDOW = 28
DAY_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
Rank = Literal["exploited", "high", "moderate", "low", "promised", "reliability"]
SECURITY = ("exploited", "high", "moderate", "low")
Name = Field(min_length=1, max_length=60)


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Client(Strict):
    id: str = Field(min_length=1, max_length=30)
    name: str = Name
    slo: float = Field(ge=90, le=99.999)
    reserve_pct: float = Field(default=20, ge=0, le=100)
    planned_counts: bool = True
    window_days: list[int] = Field(max_length=7)
    extra_days: list[int] = Field(default=[], max_length=14)  # single days of this plan the client has opened
    notice_days: int = Field(ge=0, le=30)
    freeze_from: Date | None = None
    freeze_to: Date | None = None

    @model_validator(mode="after")
    def sane(self):
        if any(d not in range(7) for d in self.window_days):
            raise ValueError("window days run from 0 (Monday) to 6 (Sunday)")
        if any(d not in range(HORIZON) for d in self.extra_days):
            raise ValueError("an extra window must fall inside the two weeks")
        if (self.freeze_from is None) != (self.freeze_to is None):
            raise ValueError("a freeze needs both a first and a last day")
        if self.freeze_from and self.freeze_from > self.freeze_to:
            raise ValueError("the freeze ends before it begins")
        return self


class Engineer(Strict):
    id: str = Field(min_length=1, max_length=30)
    name: str = Name
    hours: list[float] = Field(min_length=2, max_length=2)
    access: list[str] = Field(max_length=10)

    @model_validator(mode="after")
    def sane(self):
        if any(not 0 <= h <= 60 for h in self.hours):
            raise ValueError("hours in a week run from 0 to 60")
        return self


class Change(Strict):
    id: str = Field(min_length=1, max_length=30)
    client: str
    title: str = Field(min_length=1, max_length=90)
    rank: Rank
    date: Date | None = None  # found, for a security fix; promised for, for a client request
    downtime: float = Field(ge=0, le=1440)
    hours: float = Field(ge=0, le=60)
    shares_restart: bool = False
    prevents: float = Field(default=0, ge=0, le=5000)

    @model_validator(mode="after")
    def sane(self):
        if self.rank != "reliability" and self.date is None:
            raise ValueError("a security fix needs the day it was found, a promised change its date")
        if self.date and not Date(2000, 1, 1) <= self.date <= Date(2100, 12, 31):
            raise ValueError("the date must lie between 2000 and 2100")
        return self


class Incident(Strict):
    client: str
    date: Date
    minutes: float = Field(gt=0, le=40320)
    note: str = Field(default="", max_length=90)


class Days(Strict):
    exploited: int = Field(default=14, ge=1, le=365)
    high: int = Field(default=30, ge=1, le=365)
    moderate: int = Field(default=90, ge=1, le=365)
    low: int = Field(default=180, ge=1, le=730)


class Points(Strict):
    exploited: float = Field(default=100, ge=0, le=1000)
    high: float = Field(default=40, ge=0, le=1000)
    moderate: float = Field(default=15, ge=0, le=1000)
    low: float = Field(default=5, ge=0, le=1000)
    promised: float = Field(default=25, ge=0, le=1000)


class Week(Strict):
    start: Date
    clients: list[Client] = Field(min_length=1, max_length=10)
    engineers: list[Engineer] = Field(max_length=12)
    changes: list[Change] = Field(max_length=40)
    incidents: list[Incident] = Field(default=[], max_length=100)
    days: Days = Days()
    points: Points = Points()

    @model_validator(mode="after")
    def sane(self):
        ids = {c.id for c in self.clients}
        for what, rows in (("client", self.clients), ("engineer", self.engineers), ("change", self.changes)):
            if len({r.id for r in rows}) != len(rows):
                raise ValueError(f"two rows share one {what} id")
        for r in [*self.changes, *self.incidents]:
            if r.client not in ids:
                raise ValueError(f"no client is called '{r.client}'")
        if any(a not in ids for e in self.engineers for a in e.access):
            raise ValueError("an engineer has access to a client that is not in the list")
        if any(i.date > self.start for i in self.incidents):
            raise ValueError("an outage is dated after the first day of the plan")
        if not Date(2000, 1, 3) <= self.start <= Date(2100, 1, 1):
            raise ValueError("the first day of the plan must lie between 2000 and 2100")
        return self

    def client(self, cid: str) -> Client:
        return next(c for c in self.clients if c.id == cid)

    def change(self, cid: str) -> Change | None:
        return next((c for c in self.changes if c.id == cid), None)

    def day(self, d: int) -> Date:
        return self.start + timedelta(days=d)


def due(week: Week, c: Change) -> Date | None:
    if c.rank == "reliability":
        return None
    if c.rank == "promised":
        return c.date
    return c.date + timedelta(days=getattr(week.days, c.rank))


def due_index(week: Week, c: Change) -> int | None:
    when = due(week, c)
    return None if when is None else (when - week.start).days


def allowance(slo: float) -> float:
    return WINDOW * 24 * 60 * (100 - slo) / 100


def spent(week: Week, cid: str, d: int) -> float:
    """Bad minutes still inside the 28 days that end on day d."""
    last = week.day(d)
    first = last - timedelta(days=WINDOW - 1)
    return sum(i.minutes for i in week.incidents if i.client == cid and first <= i.date <= last)


def usable(week: Week, cid: str, d: int) -> float:
    """Minutes that planned work may use up to and including day d, after incidents and the reserve."""
    c = week.client(cid)
    return max(0.0, allowance(c.slo) * (1 - c.reserve_pct / 100) - spent(week, cid, d))


def closed(week: Week, cid: str, d: int) -> str:
    """Why no change may run for this client on day d, or an empty string."""
    c, day = week.client(cid), week.day(d)
    if d in c.extra_days:
        return ""  # agreed with the client by name, so neither notice nor freeze stands in the way
    if c.freeze_from and c.freeze_from <= day <= c.freeze_to:
        return "freeze"
    if day.weekday() not in c.window_days:
        return "no window"
    if d < c.notice_days:
        return "notice"
    return ""


def fmt(day: Date) -> str:
    return f"{DAY_NAMES[day.weekday()]} {day.day} {day:%b}"


def num(x: float) -> str:
    return f"{x:.1f}".removesuffix(".0")
