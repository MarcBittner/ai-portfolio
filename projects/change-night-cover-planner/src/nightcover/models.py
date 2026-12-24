from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Id = Annotated[str, Field(min_length=1, max_length=60)]
Name = Annotated[str, Field(min_length=1, max_length=80)]
Night = Annotated[int, Field(ge=0, le=6)]
WHY = 2000
Hours = Annotated[int, Field(ge=0, le=60)]


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Person(Model):
    id: Id
    name: Name
    hours: Hours
    off: Annotated[list[Night], Field(max_length=7)] = []


class System(Model):
    id: Id
    name: Name
    customers: bool
    nights: Annotated[list[Night], Field(max_length=7)]
    packages: Annotated[list[Annotated[str, Field(max_length=60)]], Field(max_length=20)] = []
    restore_tested: date | None = None
    runbook_tested: date | None = None
    # person id -> 2 brings it back alone, 1 needs the runbook, absent or 0 cannot
    skills: dict[Id, Literal[0, 1, 2]] = Field(default_factory=dict, max_length=10)


class Change(Model):
    id: Id
    title: Name
    system: Id
    hours: Annotated[int, Field(ge=1, le=60)]
    due: date | None = None
    why: Annotated[str, Field(max_length=WHY)] = ""
    after: Id | None = None
    # None: the planner decides. -1: not this week. 0 to 6: that night, whatever the rules say.
    pin: Annotated[int, Field(ge=-1, le=6)] | None = None


class OnCall(Model):
    first: Id
    second: Id


class Drill(Model):
    system: Id
    learner: Id
    teacher: Id


class Week(Model):
    monday: date
    frozen: Annotated[list[Night], Field(max_length=7)] = []
    people: Annotated[list[Person], Field(min_length=1, max_length=10)]
    systems: Annotated[list[System], Field(min_length=1, max_length=12)]
    oncall: Annotated[list[OnCall], Field(min_length=7, max_length=7)]
    changes: Annotated[list[Change], Field(max_length=14)] = []
    drills: Annotated[list[Drill], Field(max_length=6)] = []

    @model_validator(mode="after")
    def names_exist(self):
        people, systems, changes = ({x.id for x in xs} for xs in (self.people, self.systems, self.changes))
        if len(people) < len(self.people) or len(systems) < len(self.systems) or len(changes) < len(self.changes):
            raise ValueError("Two entries have the same id")
        if any(o.first not in people or o.second not in people for o in self.oncall):
            raise ValueError("Someone on call is not in the team")
        if any(c.system not in systems for c in self.changes):
            raise ValueError("A change names a system that is not in the list")
        after = {c.id: c.after for c in self.changes}
        for start in after:
            seen, at = set(), start
            while at := after.get(at):
                if at == start or at in seen:
                    raise ValueError("Two changes wait for each other")
                if at not in changes:
                    raise ValueError("A change waits for one that is not in the list")
                seen.add(at)
        if any(d.system not in systems or d.learner not in people or d.teacher not in people for d in self.drills):
            raise ValueError("A drill names a person or system that is not in the list")
        if not 2000 <= self.monday.year <= 2100:
            raise ValueError("The year has to lie between 2000 and 2100")
        if self.monday.weekday():
            raise ValueError("The week has to start on a Monday")
        return self
