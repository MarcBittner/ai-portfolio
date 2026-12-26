"""One week of one team: the jobs, the people, the maintenance windows."""
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints, model_validator

DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]
WORKDAYS = DAYS[:5]
Day = Literal["Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]
Kind = Literal["directive", "audit", "own", "none"]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
Short = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]


class Job(BaseModel):
    id: Short
    name: Name
    system: Short
    hours: float = Field(gt=0, le=12)
    skill: Short
    where: Literal["desk", "window"]
    due: Day | Literal["later"]
    kind: Kind
    after: list[Short] = Field(default=[], max_length=6)
    apart: list[Short] = Field(default=[], max_length=6)
    not_before: Day = "Mon"


class Person(BaseModel):
    name: Short
    can: list[Short] = Field(max_length=12)
    learning: list[Short] = Field(default=[], max_length=12)
    hours: list[Annotated[float, Field(ge=0, le=12)]] = Field(min_length=5, max_length=5)
    windows: int = Field(ge=0, le=6)
    away: list[Day] = []
    vendor: bool = False  # booked for one day, so no share of it is held back for incidents


class Window(BaseModel):
    day: Day
    hours: float = Field(gt=0, le=12)
    systems: list[Short] = Field(min_length=1, max_length=12)


class Place(BaseModel):
    person: Short
    block: Short


class Week(BaseModel):
    jobs: list[Job] = Field(min_length=1, max_length=40)
    people: list[Person] = Field(min_length=1, max_length=12)
    windows: list[Window] = Field(max_length=6)
    reserve: int = Field(default=20, ge=0, le=60)

    @model_validator(mode="after")
    def fits_together(self):
        ids = [j.id for j in self.jobs]
        names = [p.name for p in self.people]
        for label, values in (("job id", ids), ("person", names), ("window day", [w.day for w in self.windows])):
            twice = next((v for v in values if values.count(v) > 1), None)
            if twice:
                raise ValueError(f"the {label} {twice} is there twice")
        for j in self.jobs:
            unknown = next((x for x in j.after + j.apart if x not in ids), None)
            if unknown:
                raise ValueError(f"job {j.id} points to {unknown}, and there is no such job")
            if j.id in j.after + j.apart:
                raise ValueError(f"job {j.id} points to itself")
        waits = {j.id: set(j.after) for j in self.jobs}
        while free := [i for i, a in waits.items() if not a]:
            for i in free:
                del waits[i]
            for a in waits.values():
                a.difference_update(free)
        if waits:
            raise ValueError(f"these jobs wait for each other in a circle: {', '.join(sorted(waits))}")
        return self


def window_block(day: str) -> str:
    return f"{day} window"


def order(block: str) -> int:
    """Blocks in time order: Monday, Monday window, Tuesday, ..."""
    return DAYS.index(block[:3]) * 2 + block.endswith("window")


def desk_hours(week: Week, person: Person, day: str) -> float:
    """Hours of one day that may be promised, after the share held back for incidents."""
    if day in person.away or day not in WORKDAYS:
        return 0
    held = 0 if person.vendor else week.reserve
    return round(person.hours[WORKDAYS.index(day)] * (100 - held) / 100, 2)


def serves(window: Window, job: Job) -> bool:
    return "any" in window.systems or job.system in window.systems


def on_time(job: Job, place: Place | None) -> bool:
    return job.due == "later" or (place is not None and DAYS.index(place.block[:3]) <= DAYS.index(job.due))
