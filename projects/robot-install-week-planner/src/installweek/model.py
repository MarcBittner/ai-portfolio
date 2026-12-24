from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .geo import locate

SKILLS = ("mech", "elec", "plc", "robot", "vision", "safety")
SKILL_NAMES = {"mech": "mechanical", "elec": "electrical", "plc": "PLC", "robot": "robot program", "vision": "vision",
               "safety": "safety sign-off"}
HORIZON_DAYS = 10
HELD_DAY = 15

Skill = Literal["mech", "elec", "plc", "robot", "vision", "safety"]
Day = Annotated[int, Field(ge=1, le=HORIZON_DAYS)]
Level = Annotated[int, Field(ge=0, le=3)]
Name = Annotated[str, Field(min_length=1, max_length=40)]
Number = Annotated[float, Field(ge=0, le=1_000_000, allow_inf_nan=False)]

# kind: (label, unit, share of the limit that may be used; None means have must reach need)
CHECKS = {
    "air": ("Air pressure at the drop", "psi", None),
    "dc24": ("24 V load on the supply", "A", 0.8),
    "payload": ("Part plus gripper at full reach", "kg", 0.9),
    "io": ("I/O signals tested with the PLC", "", None),
    "guarding": ("Guarding and scanner in place", "", None),
    "parts": ("Real production parts on site", "", None),
}


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Check(Strict):
    kind: Literal["air", "dc24", "payload", "io", "guarding", "parts"]
    have: Number
    need: Number
    fixed_by: Day | None = None

    @property
    def limit(self) -> float:
        share = CHECKS[self.kind][2]
        return round(self.need * share, 2) if share else self.need

    @property
    def ok(self) -> bool:
        return self.have <= self.limit if CHECKS[self.kind][2] else self.have >= self.need


class Task(Strict):
    skill: Skill
    level: Annotated[int, Field(ge=1, le=3)]
    days: Annotated[float, Field(ge=0.5, le=10)]
    note: Annotated[str, Field(max_length=160)] = ""


class Job(Strict):
    id: Name
    site: Name
    city: Name
    work: Name
    due: Day
    late_cost: Number
    tasks: Annotated[list[Task], Field(min_length=1, max_length=8)]
    checks: Annotated[list[Check], Field(max_length=6)] = []
    booked: Name | None = None
    started: bool = False
    ready_from: Day = 1
    trouble: Annotated[str, Field(max_length=300)] = ""
    pin: Name | None = None


class Person(Strict):
    name: Name
    home: Name
    manager: bool = False
    skills: dict[Skill, Level] = {}
    recent_hours: Annotated[float, Field(ge=0, le=100)] = 40
    off: Annotated[list[Day], Field(max_length=HORIZON_DAYS)] = []
    at: Name | None = None


class Policy(Strict):
    manager_hours: Annotated[int, Field(ge=0, le=80)] = 20
    max_nights: Annotated[int, Field(ge=0, le=14)] = 6
    trip_cost: Number = 700
    change_cost: Number = 400
    manager_hour_cost: Number = 100


class Territory(Strict):
    people: Annotated[list[Person], Field(min_length=1, max_length=8)]
    jobs: Annotated[list[Job], Field(min_length=1, max_length=10)]
    policy: Policy = Policy()

    @model_validator(mode="after")
    def consistent(self):
        names = [p.name for p in self.people]
        ids = [j.id for j in self.jobs]
        for what, values in (("person", names), ("job", ids)):
            twice = {v for v in values if values.count(v) > 1}
            if twice:
                raise ValueError(f"{what} {min(twice)!r} is listed twice")
        if sum(p.manager for p in self.people) > 1:
            raise ValueError("only one person can be the manager")
        for p in self.people:
            if p.name == "hold":
                raise ValueError("'hold' means that nobody takes a job; give the person another name")
            if locate(p.home) is None:
                raise ValueError(f"home {p.home!r} of {p.name} is not in the city list; use 'latitude longitude'")
            if p.at is not None and p.at not in ids:
                raise ValueError(f"{p.name} is at job {p.at!r}, which is not in the list")
        for j in self.jobs:
            if locate(j.city) is None:
                raise ValueError(f"city {j.city!r} of job {j.id} is not in the city list; use 'latitude longitude'")
            for field in ("booked", "pin"):
                who = getattr(j, field)
                if who is not None and who not in names and not (field == "pin" and who == "hold"):
                    raise ValueError(f"job {j.id} names {who!r}, who is not in the team")
            kinds = [c.kind for c in j.checks]
            if len(kinds) != len(set(kinds)):
                raise ValueError(f"job {j.id} has the same check twice")
        return self
