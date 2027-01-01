"""The plan a visitor edits, and the checks that name the row that is wrong."""
from datetime import date, timedelta

from pydantic import BaseModel, ConfigDict, Field, model_validator

HORIZON = 180  # working days simulated; a promise may lie at most MAX_AHEAD away so that lateness stays visible
MAX_AHEAD = 120

Name = Field(min_length=1, max_length=120)
Id = Field(min_length=1, max_length=40)


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Away(Strict):
    start: date
    end: date
    why: str = Field("leave", max_length=40)


class Person(Strict):
    name: str = Field(min_length=1, max_length=40)
    knows: list[str] = Field(default_factory=list, max_length=20)
    away: list[Away] = Field(default_factory=list, max_length=20)


class SupportWeek(Strict):
    monday: date
    person: str


class Promise(Strict):
    id: str = Id
    name: str = Name
    to: str = Field(min_length=1, max_length=60)
    due: date


class Workaround(Strict):
    what: str = Name
    days: float = Field(ge=0, le=60)


class Handover(Strict):
    id: str = Id
    what: str = Name
    team: str = Field(min_length=1, max_length=60)
    due: date
    arrived: bool = False
    workaround: Workaround | None = None


class Cut(Strict):
    what: str = Name
    days: float = Field(gt=0, le=60)


class Item(Strict):
    id: str = Id
    title: str = Name
    promise: str
    area: str = Field(min_length=1, max_length=40)
    owner: str
    reviewer: str
    days: float = Field(gt=0, le=60, description="working days left, as estimated by the squad")
    after: list[str] = Field(default_factory=list, max_length=20)
    handover: str | None = None
    cut: Cut | None = None


class Finished(Strict):
    title: str = Field("", max_length=120)
    estimate: float = Field(gt=0, le=100)
    actual: float = Field(gt=0, le=200)


class PastHandover(Strict):
    team: str = Field(min_length=1, max_length=60)
    days_late: int = Field(ge=-30, le=90)


class Decision(Strict):
    en: str = Field(max_length=400)
    fr: str = Field(max_length=400)
    event: bool = False


class Plan(Strict):
    today: date
    hold_at: int = Field(80, ge=50, le=95, description="a promise holds from this chance on")
    review_days: float = Field(0.5, ge=0.1, le=5)
    support_share: float = Field(0.6, ge=0, le=1, description="part of a day that support duty takes")
    learning_factor: float = Field(1.5, ge=1, le=4, description="longer when the area is new to the person")
    people: list[Person] = Field(min_length=2, max_length=10)
    support: list[SupportWeek] = Field(default_factory=list, max_length=40)
    promises: list[Promise] = Field(min_length=1, max_length=8)
    handovers: list[Handover] = Field(default_factory=list, max_length=12)
    items: list[Item] = Field(min_length=1, max_length=30)
    history: list[Finished] = Field(default_factory=list, max_length=300)
    past_handovers: list[PastHandover] = Field(default_factory=list, max_length=300)
    decisions: list[Decision] = Field(default_factory=list, max_length=60)

    @model_validator(mode="after")
    def consistent(self):
        problems = list(_problems(self))
        if problems:
            raise ValueError(" | ".join(problems[:8]))
        return self

    def person(self, name: str) -> Person:
        return next(p for p in self.people if p.name == name)

    def item(self, id_: str) -> Item:
        return next(i for i in self.items if i.id == id_)

    def promise(self, id_: str) -> Promise:
        return next(p for p in self.promises if p.id == id_)

    def handover(self, id_: str) -> Handover:
        return next(h for h in self.handovers if h.id == id_)


def _problems(plan: Plan):
    if plan.today.weekday() > 4:
        yield "Today must be a working day, Monday to Friday."
    people = [p.name for p in plan.people]
    for label, ids in (("person", people), ("promise", [p.id for p in plan.promises]),
                       ("handover", [h.id for h in plan.handovers]), ("work item", [i.id for i in plan.items])):
        for twice in sorted({x for x in ids if ids.count(x) > 1}):
            yield f'The {label} "{twice}" is listed twice.'
    for p in plan.people:
        for a in p.away:
            if a.end < a.start:
                yield f"{p.name}: days away end before they start."
    for s in plan.support:
        if s.person not in people:
            yield f'Support duty from {s.monday}: "{s.person}" is not in the squad.'
        if s.monday.weekday() != 0:
            yield f"Support duty from {s.monday}: the week must start on a Monday."
    mondays = [s.monday for s in plan.support]
    for twice in sorted({m for m in mondays if mondays.count(m) > 1}):
        yield f"Support duty from {twice}: the week has two people."
    for p in plan.promises:
        if p.due < plan.today:
            yield f'Promise "{p.name}": the date {p.due} is before today.'
        elif to_index(plan.today, p.due) > MAX_AHEAD:
            yield f'Promise "{p.name}": the date is more than {MAX_AHEAD} working days away.'
        if not any(i.promise == p.id for i in plan.items):
            yield f'Promise "{p.name}" has no work item.'
    for h in plan.handovers:
        if to_index(plan.today, h.due) > MAX_AHEAD:
            yield f'Handover "{h.what}": the date is more than {MAX_AHEAD} working days away.'
    ids = {i.id for i in plan.items}
    for i in plan.items:
        if i.owner not in people:
            yield f'"{i.title}": the owner "{i.owner}" is not in the squad.'
        if i.reviewer not in people:
            yield f'"{i.title}": the reviewer "{i.reviewer}" is not in the squad.'
        if i.owner == i.reviewer:
            yield f'"{i.title}": {i.owner} cannot review their own work.'
        if i.promise not in {p.id for p in plan.promises}:
            yield f'"{i.title}": the promise "{i.promise}" does not exist.'
        if i.handover and i.handover not in {h.id for h in plan.handovers}:
            yield f'"{i.title}": the handover "{i.handover}" does not exist.'
        if i.cut and i.cut.days > i.days:
            yield f'"{i.title}": the part that can wait is larger than the work itself.'
        for other in i.after:
            if other not in ids:
                yield f'"{i.title}": it waits for "{other}", which does not exist.'
    if all(o in ids for i in plan.items for o in i.after):
        loop = _loop({i.id: i.after for i in plan.items})
        if loop:
            yield f"These items wait for each other in a circle: {', '.join(loop)}."


def _loop(after: dict[str, list[str]]) -> list[str]:
    left = dict(after)
    while True:
        free = [k for k, deps in left.items() if not any(d in left for d in deps)]
        if not free:
            return sorted(left)
        for k in free:
            del left[k]


def to_index(today: date, day: date) -> int:
    """Working days from today; a weekend day counts as the Monday after it, negative when in the past."""
    while day.weekday() > 4:
        day += timedelta(1)
    weeks, rest = divmod((day - (today - timedelta(today.weekday()))).days, 7)
    return weeks * 5 + rest - today.weekday()


def due_index(today: date, day: date) -> int:
    """The last working day on or before a due date: work cannot use a weekend."""
    while day.weekday() > 4:
        day -= timedelta(1)
    return to_index(today, day)


def to_date(today: date, index: int) -> date:
    weeks, rest = divmod(today.weekday() + index, 5)
    return today - timedelta(today.weekday()) + timedelta(weeks * 7 + rest)
