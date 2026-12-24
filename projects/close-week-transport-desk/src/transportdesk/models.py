"""What the desk knows about the queue, production, the calendar and the team."""

from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

MAX_QUEUE = 14

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Objects = Annotated[list[Name], Field(max_length=12)]
Hours = Annotated[int, Field(ge=0, le=200)]
Money = Annotated[int, Field(ge=0, le=100_000_000)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Transport(Strict):
    id: Name
    title: Title
    released: datetime
    developer: Name
    objects: Annotated[Objects, Field(min_length=1)]
    uses: Objects = []
    test: Literal["passed", "open", "failed"]
    test_due: date | None = None
    approver: str = Field(default="", max_length=60)
    in_close: bool = False
    miss_cost: Money = 0
    day_cost: Money = 0
    watcher: Name
    watch_hours: Hours = 0
    rework_hours: Hours = 0
    clean: bool = False


class Imported(Strict):
    id: Name
    title: Title
    released: datetime
    objects: Annotated[Objects, Field(min_length=1)]


class Person(Strict):
    name: Name
    hours: Hours
    close_hours: Hours = 0
    incident_hours: Hours = 0

    @property
    def free(self) -> int:
        return max(0, self.hours - self.close_hours - self.incident_hours)


class Calendar(Strict):
    first: date
    second: date
    freeze: date
    reopen: date
    nights: int = Field(default=1, ge=0, le=10)

    @model_validator(mode="after")
    def in_order(self):
        if not self.first < self.second <= self.freeze < self.reopen:
            raise ValueError("the dates must run: first import, second import, freeze, reopening")
        if (self.reopen - self.first).days > 60:
            raise ValueError("the reopening must be within 60 days of the first import")
        return self


class Desk(Strict):
    calendar: Calendar
    queue: Annotated[list[Transport], Field(min_length=1, max_length=MAX_QUEUE)]
    production: Annotated[list[Imported], Field(max_length=60)] = []
    team: Annotated[list[Person], Field(min_length=1, max_length=12)]

    @model_validator(mode="after")
    def fits_together(self):
        ids = [t.id for t in self.queue] + [p.id for p in self.production]
        twice = next((i for i in ids if ids.count(i) > 1), None)
        if twice:
            raise ValueError(f"transport {twice} is listed twice")
        names = [p.name for p in self.team]
        if len(set(names)) < len(names):
            raise ValueError("a person is listed twice in the team")
        for t in self.queue:
            for role, who in (("developer", t.developer), ("watcher", t.watcher)):
                if who not in names:
                    raise ValueError(f"{t.id}: the {role} {who!r} is not in the team")
        zones = {t.released.tzinfo is None for t in [*self.queue, *self.production]}
        if len(zones) > 1:
            raise ValueError("give all release times with a time zone, or all without")
        return self
