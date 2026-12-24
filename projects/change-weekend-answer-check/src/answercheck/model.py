"""The brief as data. Times are written "Sat 20:00" and compared as minutes from midnight of the first day."""
import re
from functools import cached_property
from typing import Annotated

import yaml
from pydantic import AfterValidator, BaseModel, ConfigDict, Field, ValidationError, model_validator

DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
DAY = 1440
MAX_YAML = 20_000


def _time(text: str) -> str:
    m = re.fullmatch(r"\s*(mon|tue|wed|thu|fri|sat|sun)[a-z]*\s+(\d{1,2}):(\d{2})\s*", text, re.I)
    if not m or int(m[2]) > 23 or int(m[3]) > 59:
        raise ValueError(f'"{text[:40]}" is not a day and time such as Sat 20:00')
    return f"{m[1].capitalize()} {int(m[2]):02d}:{m[3]}"


When = Annotated[str, AfterValidator(_time)]
Name = Annotated[str, Field(min_length=1, max_length=60)]
Names = Annotated[list[Name], Field(max_length=8)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Window(Strict):
    opens: When
    closes: When


class Freeze(Strict):
    system: Name
    starts: When
    ends: When
    reason: str = Field(default="", max_length=200)


class Person(Strict):
    name: Name
    on: When
    off: When
    also: Names = []


class Change(Strict):
    id: str = Field(pattern=r"^[A-Za-z]{1,8}-?\d{1,5}$")
    title: str = Field(min_length=3, max_length=80)
    also: Names = []
    minutes: int = Field(gt=0, le=2880)
    backout: int = Field(ge=0, le=2880)
    can_do: Annotated[list[Name], Field(min_length=1, max_length=6)]
    approved_by: Name | None = None
    after: Names = []
    takes_down: Names = []
    uses: Names = []
    backup_ready: When | None = None
    due: When | None = None
    must: bool = True


class Scenario(Strict):
    title: str = Field(min_length=1, max_length=120)
    brief: str = Field(default="", max_length=3000)
    first_day: str
    windows: list[Window] = Field(min_length=1, max_length=4)
    freezes: list[Freeze] = Field(default=[], max_length=6)
    people: list[Person] = Field(min_length=1, max_length=6)
    changes: list[Change] = Field(min_length=1, max_length=8)

    @model_validator(mode="after")
    def consistent(self):
        if self.first_day not in DAYS:
            raise ValueError(f"first_day must be one of {', '.join(DAYS)}")
        for what, items in (("change", [c.id for c in self.changes]), ("person", [p.name for p in self.people])):
            twice = {i for i in items if items.count(i) > 1}
            if twice:
                raise ValueError(f"{what} {sorted(twice)[0]} is listed twice")
        people, ids = {p.name for p in self.people}, {c.id for c in self.changes}
        for c in self.changes:
            for p in [*c.can_do, *([c.approved_by] if c.approved_by else [])]:
                if p not in people:
                    raise ValueError(f"{c.id} names {p}, who is not in the list of people")
            for a in c.after:
                if a not in ids:
                    raise ValueError(f"{c.id} comes after {a}, which is not in the list of changes")
        done: set[str] = set()
        while len(done) < len(ids):
            ready = {c.id for c in self.changes if c.id not in done and set(c.after) <= done}
            if not ready:
                raise ValueError(f"these changes wait for each other: {', '.join(sorted(ids - done))}")
            done |= ready
        spans = [("window", w.opens, w.closes) for w in self.windows]
        spans += [(f"freeze on {f.system}", f.starts, f.ends) for f in self.freezes]
        spans += [(f"shift of the {p.name}", p.on, p.off) for p in self.people]
        for what, a, b in spans:
            if self.t(a) >= self.t(b):
                raise ValueError(f"{what} ends before it starts ({a} to {b}; the week begins on {self.first_day})")
        return self

    def t(self, when: str) -> int:
        day, clock = when.split()
        h, m = clock.split(":")
        return (DAYS.index(day) - DAYS.index(self.first_day)) % 7 * DAY + int(h) * 60 + int(m)

    @cached_property
    def by_id(self) -> dict[str, Change]:
        return {c.id: c for c in self.changes}

    @cached_property
    def person(self) -> dict[str, Person]:
        return {p.name: p for p in self.people}

    @cached_property
    def opens(self) -> int:
        return min(self.t(w.opens) for w in self.windows)


def fmt(sc: Scenario, t: int) -> str:
    return f"{DAYS[(DAYS.index(sc.first_day) + t // DAY) % 7]} {t % DAY // 60:02d}:{t % 60:02d}"


def plain_error(err: dict, loc: tuple) -> str:
    """One pydantic error in words: ("changes", 0, "minutes") becomes "changes 1, minutes"."""
    where = ", ".join(str(p) for p in loc if not isinstance(p, int))
    for n, p in enumerate(loc):
        if isinstance(p, int) and n and isinstance(loc[n - 1], str):
            where = where.replace(loc[n - 1], f"{loc[n - 1]} {p + 1}", 1)
    msg = err["msg"].replace("Value error, ", "").replace("Input should be", "this should be")
    msg = msg.replace("Extra inputs are not permitted", "this field is not known").replace("Field r", "this field is r")
    return f"{where}: {msg}" if where else msg


def plain_errors(e: ValidationError) -> str:
    return "; ".join(plain_error(err, err["loc"]) for err in e.errors()[:3])


def from_yaml(text: str) -> Scenario:
    if len(text) > MAX_YAML:
        raise ValueError("The brief is longer than 20,000 characters")
    try:
        if any(isinstance(t, (yaml.AliasToken, yaml.AnchorToken)) for t in yaml.scan(text)):
            raise ValueError("YAML anchors and aliases are not accepted")
        data = yaml.safe_load(text)
    except yaml.YAMLError as e:
        mark = getattr(e, "problem_mark", None)
        raise ValueError(f"Not valid YAML{f' at line {mark.line + 1}' if mark else ''}") from e
    except RecursionError as e:
        raise ValueError("Not valid YAML: nested too deeply") from e
    if isinstance(data, dict) and isinstance(data.get("scenario"), dict):
        data = data["scenario"]
    if not isinstance(data, dict):
        raise ValueError("The brief must be a YAML mapping with title, windows, people and changes")
    # YAML 1.1 reads the bare keys `on` and `off` as true and false
    people = data.get("people")
    if isinstance(people, list):
        data["people"] = [{{True: "on", False: "off"}.get(k, k) if isinstance(k, bool) else k: v
                           for k, v in p.items()} if isinstance(p, dict) else p for p in people]
    try:
        return Scenario.model_validate(data)
    except ValidationError as e:
        raise ValueError(plain_errors(e)) from e


def to_yaml(sc: Scenario) -> str:
    return yaml.safe_dump(sc.model_dump(exclude_defaults=True) | {"changes": [
        c.model_dump(exclude_defaults=True) | {"must": c.must} for c in sc.changes]},
        sort_keys=False, allow_unicode=True, width=110)
