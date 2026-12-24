"""The plan: who is on the bench, what is already promised, and what is being asked for."""
import re
from datetime import date
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

Kind = Literal["presales", "implementation", "expansion", "product"]
DateType = Literal["renewal", "fixed", "target"]
Label = Annotated[str, AfterValidator(lambda s: re.sub(r"\s+", " ", s).strip()), Field(min_length=1, max_length=80)]
Skill = Annotated[str, AfterValidator(lambda s: re.sub(r"\s+", " ", s).strip().lower()), Field(min_length=1, max_length=30)]


LIMITS = {"greater_than_equal": ("at least", "ge"), "less_than_equal": ("at most", "le"), "greater_than": ("more than", "gt")}


def plain(errors: list[dict], doc=None) -> list[str]:
    """Validation errors in the reader's words: the engineer, customer or package by name, then what is wrong."""
    out = []
    for d in errors:
        path, at = [], doc
        for step in d["loc"]:
            try:
                at = at[step]
            except (KeyError, IndexError, TypeError):
                at = None
            if isinstance(step, str):
                path.append("first Monday" if step == "start" else step.replace("_", " "))
            elif isinstance(at, dict) and (name := at.get("name") or at.get("customer")):
                path[-1:] = [str(name)[:80]]
        kind, ctx = d["type"], d.get("ctx", {})
        if kind in LIMITS:
            word, key = LIMITS[kind]
            said = f"must be {word} {ctx[key]:g}"
        elif kind in ("too_long", "string_too_long"):
            said = f"holds at most {ctx['max_length']}" + (" characters" if kind[0] == "s" else "")
        elif kind in ("too_short", "string_too_short"):
            said = f"needs at least {ctx['min_length']}" + (" characters" if kind[0] == "s" else "")
        elif kind.startswith(("float", "int", "finite")):
            said = "must be a whole number" if kind == "int_from_float" else "must be a number"
        elif kind.startswith("date"):
            said = "must be a date"
        elif kind == "missing":
            said = "is missing"
        elif kind == "literal_error":
            said = f"must be {ctx['expected'].replace(chr(39), '')}"
        else:
            said = d["msg"].removeprefix("Value error, ")
        where = ", ".join(x for x in path if x not in ("body", "plan"))
        out.append(f"{where}: {said}" if where else said)
    return out


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Rules(Strict):
    switch_hours: float = Field(4, ge=0, le=20)
    max_parallel: int = Field(3, ge=1, le=6)
    handover_hours: float = Field(8, ge=0, le=80)
    learning_factor: float = Field(1.5, ge=1, le=4)
    min_overlap: float = Field(4, ge=0, le=8)
    test_days: int = Field(14, ge=0, le=90)


class Engineer(Strict):
    name: Label
    city: str = Field("", max_length=60)
    utc_offset: float = Field(-6, ge=-12, le=14)
    hours: float = Field(30, ge=0, le=60)
    out_weeks: list[Annotated[int, Field(ge=1, le=13)]] = Field(default_factory=list, max_length=13)
    lead: list[Skill] = Field(default_factory=list, max_length=20)
    learning: list[Skill] = Field(default_factory=list, max_length=20)


class Package(Strict):
    name: Label
    skill: Skill
    hours: float = Field(gt=0, le=1000)
    owner: str | None = Field(None, max_length=80)
    started: bool = False
    customer_facing: bool = False
    after: list[Label] = Field(default_factory=list, max_length=10)


class Engagement(Strict):
    id: str = Field(min_length=1, max_length=60, pattern=r"^[a-z0-9-]+$")
    customer: Label
    title: Label
    kind: Kind
    date_type: DateType
    due: date
    notice_days: int = Field(0, ge=0, le=180)
    miss_cost: float = Field(0, ge=0, le=100_000_000)
    value: float = Field(0, ge=0, le=1_000_000_000)
    utc_offset: float = Field(-6, ge=-12, le=14)
    place: Literal["front", "date", "paused"] = "date"
    queue_date: date | None = None
    requested_by: str = Field("", max_length=60)
    requested_owner: str = Field("", max_length=80)
    packages: list[Package] = Field(min_length=1, max_length=8)

    @model_validator(mode="after")
    def _check(self):
        names = [p.name for p in self.packages]
        if len(set(names)) != len(names):
            raise ValueError(f"{self.customer}: two packages share a name")
        if any(";" in n for n in names):
            raise ValueError(f"{self.customer}: a package name may not contain a semicolon")
        done: set[str] = set()
        left = list(self.packages)
        for p in left:
            for a in p.after:
                if a not in names:
                    raise ValueError(f"{self.customer}: '{p.name}' waits for '{a}', which is not in this engagement")
        while left:
            ready = [p for p in left if set(p.after) <= done]
            if not ready:
                raise ValueError(f"{self.customer}: packages wait for each other in a circle")
            done |= {p.name for p in ready}
            left = [p for p in left if p.name not in done]
        return self

    @property
    def promised(self) -> bool:
        return self.date_type != "target"


class Plan(Strict):
    start: date
    rules: Rules = Field(default_factory=Rules)
    engineers: list[Engineer] = Field(min_length=1, max_length=25)
    committed: list[Engagement] = Field(default_factory=list, max_length=30)
    asks: list[Engagement] = Field(default_factory=list, max_length=6)

    @model_validator(mode="after")
    def _check(self):
        if self.start.weekday() != 0:
            raise ValueError("The plan must start on a Monday")
        if not 2000 <= self.start.year <= 2100:
            raise ValueError("The plan must start between 2000 and 2100")
        names = [e.name for e in self.engineers]
        if len(set(names)) != len(names):
            raise ValueError("Two engineers share a name")
        ids = [g.id for g in self.committed + self.asks]
        if len(set(ids)) != len(ids):
            raise ValueError("Two engagements share an id")
        if sum(len(g.packages) for g in self.committed) > 80:
            raise ValueError("At most 80 committed packages")
        for g in self.committed + self.asks:
            if not 2000 <= g.due.year <= 2100:
                raise ValueError(f"{g.customer}: the date must be between 2000 and 2100")
            for p in g.packages:
                if p.owner is not None and p.owner not in names:
                    raise ValueError(f"{g.customer}: '{p.name}' belongs to '{p.owner}', who is not on the bench")
        for g in self.committed:
            for p in g.packages:
                if p.owner is None:
                    raise ValueError(f"{g.customer}: committed package '{p.name}' has no owner")
        return self
