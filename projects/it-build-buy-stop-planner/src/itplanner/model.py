"""What the planner knows: people, running work, requests with their options, and the rules for all of them."""
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints, model_validator

Skill = Literal["systems", "support", "security", "data"]
SKILLS: tuple[Skill, ...] = ("systems", "support", "security", "data")
PLAN_MONTHS = 6
VALUE_MONTHS = 12

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
Hours = Annotated[float, Field(ge=0, le=5000)]
Money = Annotated[float, Field(ge=0, le=5_000_000)]
Relief = Annotated[float, Field(ge=-5000, le=5000)]


class Running(BaseModel):
    """How something behaves month by month: what it costs and what it gives back."""

    upkeep: dict[Skill, Relief] = {}
    monthly: Money = 0
    hours_back: Hours = 0


class Option(Running):
    kind: Literal["build", "buy", "stop"]
    effort: dict[Skill, Hours] = {}
    months: Annotated[int, Field(ge=1, le=PLAN_MONTHS)] = 1
    once: Money = 0
    # The vendor would see health records, so a signed agreement comes first.
    health_data: bool = False


class Item(BaseModel):
    id: Name
    title: Name
    asked_by: Name
    # A duty has a date: it must be live by the start of this month.
    due: Annotated[int, Field(ge=2, le=PLAN_MONTHS + 1)] | None = None
    today: Running = Running()
    needs: str = ""
    # First month the health-data agreement is in force; None means the vendor has not signed.
    agreement: Annotated[int, Field(ge=1, le=PLAN_MONTHS)] | None = None
    options: Annotated[list[Option], Field(min_length=1, max_length=4)]


MAX_ITEMS = 40


def check_references(items: list[Item]) -> None:
    """Raises ValueError with a sentence when the requests do not make sense together."""
    ids = [i.id for i in items]
    if len(set(ids)) != len(ids):
        raise ValueError("two requests have the same id")
    by_id = {i.id: i for i in items}
    for item in items:
        if item.needs and item.needs not in by_id:
            raise ValueError(f"“{item.title}” needs “{item.needs}”, which is not in the list")
        seen, at = {item.id}, item.needs
        while at:
            if at in seen:
                raise ValueError(f"“{item.title}” waits for itself")
            seen.add(at)
            at = by_id[at].needs
        for n, option in enumerate(item.options):
            if any(o.kind == option.kind for o in item.options[:n]):
                raise ValueError(f"“{item.title}” has two options to {option.kind}")


class Person(BaseModel):
    name: Name
    skill: Skill
    hours: Annotated[float, Field(ge=0, le=250)] = 130
    # Last month worked; None means the person stays.
    leaves_after: Annotated[int, Field(ge=0, le=PLAN_MONTHS)] | None = None


class Load(BaseModel):
    """Daily work that comes before any project."""

    base: Hours = 0
    per_hire: Annotated[float, Field(ge=0, le=100)] = 0
    per_head: Annotated[float, Field(ge=0, le=10)] = 0


class Inputs(BaseModel):
    people: Annotated[list[Person], Field(max_length=60)]
    load: dict[Skill, Load]
    headcount: Annotated[int, Field(ge=0, le=20000)]
    hires: Annotated[int, Field(ge=0, le=500)]
    budget: Money
    staff_rate: Annotated[float, Field(ge=0, le=500)]
    it_rate: Annotated[float, Field(ge=0, le=500)]
    contractor: bool = False
    contractor_rate: Annotated[float, Field(ge=0, le=1000)] = 95
    # Hours a contractor can give per skill and month.
    contractor_hours: Hours = 130
    items: Annotated[list[Item], Field(min_length=1, max_length=MAX_ITEMS)]

    @model_validator(mode="after")
    def references(self):
        check_references(self.items)
        return self


def capacity(inputs: Inputs) -> dict[str, list[float]]:
    """Hours left for projects per skill and month after daily work. Can be below zero."""
    out = {}
    for skill in SKILLS:
        load = inputs.load.get(skill, Load())
        out[skill] = []
        for month in range(1, PLAN_MONTHS + 1):
            have = sum(p.hours for p in inputs.people
                       if p.skill == skill and (p.leaves_after is None or month <= p.leaves_after))
            heads = inputs.headcount + inputs.hires * month
            out[skill].append(have - load.base - load.per_hire * inputs.hires - load.per_head * heads)
    return out


def starts(item: Item, option: Option) -> range:
    """Months in which this option may start, before anything else is considered."""
    first = 1
    if option.health_data:
        if item.agreement is None:
            return range(0)
        first = item.agreement
    last_live = item.due if item.due else PLAN_MONTHS + 1
    return range(first, last_live - option.months + 1)


def value(inputs: Inputs, item: Item, option: Option, start: int) -> float:
    """Twelve-month worth against leaving things as they are: staff hours back, less money, less IT upkeep."""
    after = VALUE_MONTHS + 1 - (start + option.months)

    def worth(r: Running) -> float:
        return r.hours_back * inputs.staff_rate - r.monthly - sum(r.upkeep.values()) * inputs.it_rate

    return (worth(option) - worth(item.today)) * after - option.once


def spend(item: Item, option: Option, start: int) -> float:
    """Extra money over twelve months against today."""
    after = VALUE_MONTHS + 1 - (start + option.months)
    return option.once + (option.monthly - item.today.monthly) * after
