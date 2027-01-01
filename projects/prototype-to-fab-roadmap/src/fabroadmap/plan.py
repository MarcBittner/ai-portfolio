"""The roadmap as data, and the rules a plan has to keep before anything is computed from it."""
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

CHECKING = ("Validate", "Parity check", "Review", "Regression")
SUPPORT = "Support"
PROTOTYPE, VALIDATE, REVIEW, PARITY = "Prototype", "Validate", "Review", "Parity check"

def is_check(kind: str) -> bool:
    """A check reads somebody else's work. Any other step name counts as writing."""
    return kind.startswith(CHECKING)


Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
Short = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=30)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Person(Strict):
    name: Short
    craft: Short
    days: float = Field(ge=0, le=5)
    support: float = Field(ge=0, le=5)
    can: list[Short] = Field(max_length=20)
    away: int = Field(0, ge=0, le=60)

    @property
    def pace(self) -> float:
        """Days of roadmap work done in one working day."""
        return max(0.0, self.days - self.support) / 5


class Step(Strict):
    kind: Short
    owner: Short
    days: float = Field(ge=0, le=60)


class Item(Strict):
    name: Name
    kind: Short
    release: Literal[1, 2]
    cost: float = Field(ge=0, le=100_000)
    keep: bool = False
    paused: bool = False
    ai: bool = False
    steps: list[Step] = Field(min_length=1, max_length=8)

    def owners(self, kind: str) -> set[str]:
        return {s.owner for s in self.steps if s.kind.startswith(kind)}

    @property
    def writers(self) -> set[str]:
        return {s.owner for s in self.steps if not is_check(s.kind) and s.kind != PROTOTYPE}


class Done(Strict):
    step: Short
    ai: bool
    planned: float = Field(gt=0, le=200)
    actual: float = Field(gt=0, le=400)


class Plan(Strict):
    freezes: list[Annotated[int, Field(ge=1, le=26)]] = Field(min_length=2, max_length=2)
    late_share: float = Field(0.5, ge=0, le=1)  # part of the miss cost that a slip to the second release costs
    people: list[Person] = Field(min_length=1, max_length=20)
    items: list[Item] = Field(min_length=1, max_length=20)
    history: list[Done] = Field(max_length=1000)

    @model_validator(mode="after")
    def check(self):
        faults = list(self.faults())
        if faults:
            raise ValueError(faults[0])
        return self

    def faults(self):
        if self.freezes[0] >= self.freezes[1]:
            yield "The second freeze must come after the first."
        for what, names in (("person", [p.name for p in self.people]), ("item", [i.name for i in self.items])):
            twice = next((n for n in names if names.count(n) > 1), None)
            if twice:
                yield f'The {what} "{twice}" is listed twice.'
        people = {p.name: p for p in self.people}
        for item in self.items:
            kinds = [s.kind for s in item.steps]
            if len(set(kinds)) < len(kinds):
                yield f'"{item.name}" has the same step twice.'
            fault = path_fault(item)
            if fault:
                yield fault
            for step in item.steps:
                if step.owner not in people:
                    yield f'"{item.name}": {step.owner} is not in the team table.'
                else:
                    fault = owner_fault(item, step.kind, people[step.owner])
                    if fault:
                        yield fault


def path_fault(item: Item) -> str:
    """A model goes from prototype to validation to product code. Why this item leaves that path, or an empty string."""
    kinds = [s.kind for s in item.steps]
    if PROTOTYPE not in kinds and item.kind.lower() != "model":
        return ""
    if VALIDATE not in kinds:
        return f'"{item.name}" is a model without a {VALIDATE} step. Add one, with 0 days if it is done.'
    at = kinds.index(VALIDATE)
    if PROTOTYPE in kinds[at:]:
        return f'"{item.name}": {VALIDATE} must come after {PROTOTYPE}.'
    early = next((k for k in kinds[:at] if k != PROTOTYPE and not is_check(k)), None)
    return f'"{item.name}": {VALIDATE} must come before {early}.' if early else ""


def owner_fault(item: Item, kind: str, person: Person) -> str:
    """Why this person may not own this step, or an empty string."""
    if kind not in person.can:
        return f'"{item.name}": {person.name} cannot do {kind}.'
    if kind.startswith(REVIEW) and person.name in item.writers:
        return f'"{item.name}": {person.name} wrote the code and may not review it.'
    if kind == PARITY and person.name in item.writers:
        return f'"{item.name}": {person.name} wrote the code and may not do its parity check.'
    if not is_check(kind) and kind != PROTOTYPE:
        if person.name in item.owners(REVIEW):
            return f'"{item.name}": {person.name} reviews it and may not review code they wrote.'
        if person.name in item.owners(PARITY):
            return f'"{item.name}": {person.name} does the parity check and may not check code they wrote.'
    if kind == VALIDATE and person.name in item.owners(PROTOTYPE):
        return f'"{item.name}": {person.name} built the model and may not validate it.'
    if kind == PROTOTYPE and person.name in item.owners(VALIDATE):
        return f'"{item.name}": {person.name} validates the model and may not have built it.'
    return ""
