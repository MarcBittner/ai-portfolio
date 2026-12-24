"""What a visitor can send. Effort is counted in tenths of an engineer-day so all sums stay whole numbers."""

from datetime import date, timedelta
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Skill = Literal["appsec", "cloud", "infra", "payments", "ai"]
Data = Literal["card", "identity", "customer", "none"]
Kind = Literal["review", "finding", "project"]
Give = Literal["pause", "late_answer", "light", "vendor", "move_launch", "extend_fix"]

Text = Annotated[str, Field(min_length=1, max_length=120, pattern=r"\S")]
HalfDays = Annotated[float, Field(multiple_of=0.5)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Person(Strict):
    name: Text
    skills: Annotated[list[Skill], Field(min_length=1, max_length=5)]
    days_per_week: Annotated[HalfDays, Field(ge=0, le=5)] = 4
    off: Annotated[list[date], Field(max_length=60)] = []


class Item(Strict):
    id: Annotated[str, Field(min_length=1, max_length=20, pattern=r"^[A-Za-z0-9_-]+$")]
    kind: Kind
    title: Text
    owner: Text
    needs: Annotated[list[Skill], Field(min_length=1, max_length=5)]
    days: Annotated[HalfDays, Field(ge=0.5, le=40)]
    data: Data = "none"
    arrived: date

    # finding
    severity: Literal["critical", "high", "medium", "low"] | None = None
    exposure: Literal["internet", "partner", "internal"] | None = None
    exploited: bool = False
    eng_days: Annotated[int, Field(ge=0, le=60)] = 0

    # review
    launch: date | None = None
    buffer_days: Annotated[int, Field(ge=0, le=30)] = 3
    launch_fixed: bool = False
    ai_acts: bool = False

    # project
    due: date | None = None
    audit: Annotated[str, Field(max_length=120)] = ""

    @model_validator(mode="after")
    def complete(self) -> "Item":
        if self.kind == "finding" and (self.severity is None or self.exposure is None):
            raise ValueError("a finding needs severity and exposure")
        if self.kind == "review" and self.launch is None:
            raise ValueError("a design review needs a launch date")
        if self.kind == "project" and self.audit and self.due is None:
            raise ValueError("an audit commitment needs a due date")
        return self


Rate = Annotated[int, Field(ge=1, le=100)]


class Rates(Strict):
    """What giving way costs, in paused project days."""

    late_answer: Rate = 2
    light: Rate = 4
    vendor_day: Rate = 3
    launch_week: Rate = 12
    fix_week: Rate = 8


class Policy(Strict):
    review_sla: Annotated[int, Field(ge=1, le=60)] = 10
    light_days: Annotated[HalfDays, Field(ge=0.5, le=5)] = 1
    fix_days: Annotated[list[Annotated[int, Field(ge=1, le=365)]], Field(min_length=4, max_length=4)] = [7, 30, 90, 180]
    vendor_days: Annotated[int, Field(ge=0, le=200)] = 6
    vendor_start: date | None = None
    vendor_rate: Annotated[int, Field(ge=0, le=20000)] = 1900
    rates: Rates = Rates()

    @model_validator(mode="after")
    def ordered(self) -> "Policy":
        if self.fix_days != sorted(self.fix_days):
            raise ValueError("fix days must not get shorter from P1 to P4")
        return self


class Setup(Strict):
    start: date
    weeks: Annotated[int, Field(ge=1, le=8)] = 4
    holidays: Annotated[list[date], Field(max_length=60)] = []
    people: Annotated[list[Person], Field(min_length=1, max_length=12)]
    items: Annotated[list[Item], Field(max_length=40)]
    policy: Policy = Policy()

    @model_validator(mode="after")
    def consistent(self) -> "Setup":
        if self.start.weekday() != 0:
            raise ValueError("the plan must start on a Monday")
        if not 2000 <= self.start.year <= 2100:
            raise ValueError("the start date must be between 2000 and 2100")
        for label, names in (("people have the name", [p.name for p in self.people]),
                             ("pieces of work have the id", [i.id for i in self.items])):
            twice = sorted({n for n in names if names.count(n) > 1})
            if twice:
                raise ValueError(f"two {label} “{twice[0]}”, and each needs its own")
        first, last = self.start - timedelta(days=730), self.start + timedelta(days=730)
        for i in self.items:
            if not first <= i.arrived <= self.start + timedelta(days=4):
                raise ValueError(f"“{i.title}”: it must have arrived by the end of the first week, and at most two years before the plan")
            for d in (i.launch, i.due):
                if d and not first <= d <= last:
                    raise ValueError(f"“{i.title}”: {d} is more than two years from the start of the plan")
        return self


class Answer(Strict):
    item: str
    give: Give
    answer: Literal["agreed", "refused"]
    weeks: Annotated[int, Field(ge=1, le=8)] = 1


class PlanRequest(Strict):
    setup: Setup
    answers: Annotated[list[Answer], Field(max_length=200)] = []
