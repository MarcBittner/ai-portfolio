"""What a program is made of: people, work, milestones, the contract, and the events that need an answer."""
from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Id = Annotated[str, Field(pattern=r"^[A-Za-z0-9_-]{1,24}$")]
Text = Annotated[str, Field(min_length=1, max_length=160)]
Days = Annotated[int, Field(ge=0, le=250)]
Day = Annotated[date, Field(ge=date(2000, 1, 1), le=date(2100, 12, 31))]
Money = Annotated[float, Field(ge=0, le=100_000_000, allow_inf_nan=False)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Role(Strict):
    name: Text
    people: int = Field(ge=0, le=40)
    cost: Money
    bill: Money
    whole_program: bool = False


class Item(Strict):
    name: Text
    layer: Literal["platform", "bronze", "silver", "gold", "reports"]
    role: Id
    effort: Days = Field(description="person-days left")
    people: int = Field(default=2, ge=1, le=10)
    after: list[Id] = Field(default=[], max_length=20)
    earliest: Days = 0


class Milestone(Strict):
    name: Text
    due: Day
    needs: list[Id] = Field(min_length=1, max_length=20)


class Effect(Strict):
    add: dict[Id, Item] = Field(default={}, max_length=10)
    drop: list[Id] = Field(default=[], max_length=10)
    extra: dict[Id, Days] = {}
    earliest: dict[Id, Days] = {}
    after: dict[Id, list[Id]] = {}
    milestone: dict[Id, list[Id]] = {}


class Option(Effect):
    name: Text
    starts: Literal["now", "meeting", "signed"] = "now"
    charge: Literal["nothing", "standing time", "added work"] = "nothing"
    gives_up: str | None = Field(default=None, max_length=160)
    stops_overage: Id | None = None


class Event(Effect):
    name: Text
    detail: str = Field(max_length=400)
    cause: Literal["client", "new request", "us"]
    happened: Day | None = None
    weekly_overage: Money = 0
    holds: list[Id] = Field(default=[], max_length=10)
    options: dict[Id, Option] = Field(min_length=1, max_length=5)


class Contract(Strict):
    fee: Money
    spent: Money
    margin_floor: float = Field(ge=0, le=90, description="percent")
    client_reserve: Money
    notice_days: int = Field(ge=0, le=60)
    meeting: Day
    signing_days: Days


class Program(Strict):
    name: Text
    today: Day
    contract: Contract
    roles: dict[Id, Role] = Field(min_length=1, max_length=8)
    items: dict[Id, Item] = Field(min_length=1, max_length=40)
    milestones: dict[Id, Milestone] = Field(min_length=1, max_length=5)
    events: dict[Id, Event] = Field(min_length=1, max_length=6)

    @model_validator(mode="after")
    def refers_to_known_things(self):
        def known(ids, among, where):
            for i in ids:
                if i not in among:
                    raise ValueError(f"{where} names {i!r}, which does not exist")

        if self.today.weekday() > 4:
            raise ValueError("today must be a working day")
        if self.contract.fee <= 0:
            raise ValueError("the fee must be more than 0")
        packages = 1
        for i, item in self.items.items():
            known(item.after, self.items, f"item {i}: after")
            known([item.role], self.roles, f"item {i}: role")
        for i, m in self.milestones.items():
            known(m.needs, self.items, f"milestone {i}: needs")
        for e, event in self.events.items():
            packages *= len(event.options)
            known(event.holds, self.items, f"event {e}: holds")
            if event.cause == "us" and any(o.charge != "nothing" for o in event.options.values()):
                raise ValueError(f"event {e} is our own mistake, so no option can charge for it")
            for o, effect in [("", event), *event.options.items()]:
                where = f"event {e}, option {o}" if o else f"event {e}"
                everything = {**self.items, **event.add, **effect.add}
                for i, item in effect.add.items():
                    if i in self.items or (o and i in event.add):
                        raise ValueError(f"{where}: item {i!r} exists already")
                    known(item.after, everything, f"{where}: item {i}: after")
                    known([item.role], self.roles, f"{where}: item {i}: role")
                known([*effect.drop, *effect.extra, *effect.earliest, *effect.after], everything, where)
                known([x for a in effect.after.values() for x in a], everything, where)
                known(effect.milestone, self.milestones, where)
                known([x for a in effect.milestone.values() for x in a], everything, where)
                if o and effect.stops_overage:
                    known([effect.stops_overage], everything, where)
        added = [i for e in self.events.values() for x in [e, *e.options.values()] for i in x.add]
        owners = {}
        for e, event in self.events.items():
            for x in [event, *event.options.values()]:
                for i in x.add:
                    if owners.setdefault(i, e) != e:
                        raise ValueError(f"item {i!r} is added by two events")
        if packages > 300:
            raise ValueError(f"{packages} combinations of answers are too many, the limit is 300")
        if len(added) > 40:
            raise ValueError("the events add more than 40 items")
        return self
