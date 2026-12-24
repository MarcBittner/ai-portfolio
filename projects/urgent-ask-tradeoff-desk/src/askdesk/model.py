from dataclasses import dataclass, field, replace
from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator, model_validator

DISCIPLINES = ["Data", "Applications", "Identity", "Security", "Infrastructure", "Workplace"]
MAX_TASKS = 120
Discipline = Literal["Data", "Applications", "Identity", "Security", "Infrastructure", "Workplace"]
Key = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40, pattern=r"^[^*]")]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Person(Strict):
    id: Key
    name: Text
    role: str = Field("", max_length=80)
    focus: int = Field(ge=0, le=10)
    skills: dict[Discipline, Literal["learning", "qualified"]] = {}
    out: list[date] = Field([], max_length=60)
    oncall: list[date] = Field([], max_length=60)


class Task(Strict):
    id: Key
    title: Text
    discipline: Discipline
    hours: int = Field(ge=1, le=400)
    after: list[Key] = Field([], max_length=10)
    assignee: Key | None = None


class Item(Strict):
    id: Key
    title: Text
    due: date
    fixed: bool = False
    asked_by: str = Field("", max_length=80)
    why: str = Field("", max_length=240)
    state: Literal["committed", "asked", "paused"] = "committed"
    tasks: list[Task] = Field(min_length=1, max_length=20)


class Freeze(Strict):
    start: date
    end: date
    reason: Text


class Pairing(Strict):
    discipline: Discipline
    mentor: Key
    learner: Key


class Partner(Strict):
    item: Key
    discipline: Discipline


class Plan(Strict):
    start: date
    approval_percent: int = Field(15, ge=0, le=100)
    coaching_hours: int = Field(24, ge=1, le=200)
    oncall_focus: int = Field(2, ge=0, le=10)
    partner_rate: int = Field(165, ge=0, le=1000)
    partner_budget: int = Field(15000, ge=0, le=1_000_000)
    partner_onboarding_days: int = Field(5, ge=0, le=60)
    people: list[Person] = Field(min_length=1, max_length=25)
    items: list[Item] = Field(max_length=40)
    freezes: list[Freeze] = Field([], max_length=20)
    holidays: list[date] = Field([], max_length=30)
    pairings: list[Pairing] = Field([], max_length=20)
    partners: list[Partner] = Field([], max_length=40)

    @field_validator("start")
    @classmethod
    def _monday(cls, v: date) -> date:
        if v.weekday() or not 2000 <= v.year <= 2100:
            raise ValueError("The plan must start on a Monday between 2000 and 2100.")
        return v

    @model_validator(mode="after")
    def _consistent(self) -> "Plan":
        def unique(ids, what):
            seen = set()
            for i in ids:
                if i in seen:
                    raise ValueError(f"{what} {i} is used twice.")
                seen.add(i)
            return seen

        people = unique([p.id for p in self.people], "Person id")
        tasks = {t.id: t for i in self.items for t in i.tasks}
        items = {i.id: i for i in self.items}
        unique([i.id for i in self.items] + [t.id for i in self.items for t in i.tasks], "Work id")
        if len(tasks) > MAX_TASKS:
            raise ValueError(f"The plan has {len(tasks)} open tasks. This demo reads up to {MAX_TASKS}.")
        if sum(i.state == "asked" for i in self.items) > 1:
            raise ValueError("Decide on one request at a time.")
        for t in tasks.values():
            for a in t.after:
                if a not in tasks and a not in items:
                    raise ValueError(f"{t.title} waits for {a}, which is not in the plan.")
            if t.assignee and t.assignee not in people:
                raise ValueError(f"{t.title} is assigned to {t.assignee}, who is not on the team.")
        for p in self.pairings:
            if p.mentor not in people or p.learner not in people or p.mentor == p.learner:
                raise ValueError("Coaching needs two different people from the team.")
        for p in self.partners:
            if p.item not in items:
                raise ValueError(f"The partner is booked on {p.item}, which is not in the plan.")
        self._refuse_cycles(tasks, items)
        return self

    @staticmethod
    def _refuse_cycles(tasks, items):
        waits = {i: [t.id for t in tasks_] for i, tasks_ in ((i.id, i.tasks) for i in items.values())}
        waits |= {t.id: t.after for t in tasks.values()}
        done: set[str] = set()
        for root in waits:
            stack, path = [(root, iter(waits[root]))], {root}
            while stack:
                node, rest = stack[-1]
                nxt = next((n for n in rest if n not in done), None)
                if nxt is None:
                    stack.pop()
                    path.discard(node)
                    done.add(node)
                elif nxt in path:
                    raise ValueError(f"Work {node} and {nxt} wait for each other.")
                else:
                    path.add(nxt)
                    stack.append((nxt, iter(waits[nxt])))


@dataclass(frozen=True)
class Scenario:
    """The part of a plan that a trade can change. Trying one never copies the plan."""
    order: tuple[str, ...]
    paused: frozenset[str] = frozenset()
    pairings: tuple[tuple[str, str, str], ...] = ()
    partners: frozenset[tuple[str, str]] = frozenset()
    absent: frozenset[tuple[str, int]] = field(default_factory=frozenset)

    @classmethod
    def of(cls, plan: Plan, with_request: bool = True) -> "Scenario":
        return cls(order=tuple(i.id for i in plan.items if with_request or i.state != "asked"),
                   paused=frozenset(i.id for i in plan.items if i.state == "paused"),
                   pairings=tuple((p.discipline, p.mentor, p.learner) for p in plan.pairings),
                   partners=frozenset((p.item, p.discipline) for p in plan.partners))

    def but(self, **changes) -> "Scenario":
        return replace(self, **changes)


class Place(Strict):
    kind: Literal["place"]
    item: Key
    position: int = Field(ge=0, le=40)


class Pause(Strict):
    kind: Literal["pause"]
    item: Key


class Coach(Strict):
    kind: Literal["coach"]
    discipline: Discipline
    mentor: Key
    learner: Key


class Hire(Strict):
    kind: Literal["partner"]
    item: Key
    discipline: Discipline


Move = Annotated[Place | Pause | Coach | Hire, Field(discriminator="kind")]
