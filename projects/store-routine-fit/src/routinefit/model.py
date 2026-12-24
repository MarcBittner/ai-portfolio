"""What a visitor can change: stores, steps of the routine, and the money assumptions."""

from __future__ import annotations

import csv
import io
import re
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, ValidationError, model_validator

from .solver import SLOTS, Person

DAY_START = 5 * 60
LEVELS = {"associate": 0, "trained": 1, "lead": 2}
MAX_SHIFTS = 16
Level = Literal["associate", "trained", "lead"]
Anchor = Literal["open", "close", "truck", "carrier_am", "carrier_pm"]
Driver = Literal["fixed", "floor_units", "cartons", "orders", "sold"]


def slot(text: str) -> int:
    m = re.fullmatch(r"(\d{1,2}):(\d{2})", text.strip())
    minutes = int(m[1]) * 60 + int(m[2]) - DAY_START if m else -1
    if not m or int(m[2]) > 59 or not 0 <= minutes <= SLOTS * 15:
        raise ValueError(f"'{text.strip()}' is not a time between 05:00 and 24:00")
    if minutes % 15:
        raise ValueError(f"{text.strip()} is not on a quarter hour")
    return minutes // 15


def clock(s: int) -> str:
    minutes = s * 15 + DAY_START
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def _time(text: str) -> str:
    return clock(slot(text))


Time = Annotated[str, AfterValidator(_time)]


def parse_roster(text: str) -> list[Person]:
    """'lead 06:00-14:30; associate 10:00-18:30' as people named Lead 1, Associate 1, ..."""
    people: list[Person] = []
    seen: dict[str, int] = {}
    for part in (p.strip() for p in text.split(";")):
        if not part:
            continue
        m = re.fullmatch(r"(\w+)\s+(\d{1,2}:\d{2})\s*-\s*(\d{1,2}:\d{2})", part)
        if not m or m[1].lower() not in LEVELS:
            raise ValueError(f"roster entry '{part[:60]}' should look like 'trained 06:00-14:30'")
        role, a, b = m[1].lower(), slot(m[2]), slot(m[3])
        if not 8 <= b - a <= 48:
            raise ValueError(f"shift '{part}' must last between 2 and 12 hours")
        seen[role] = seen.get(role, 0) + 1
        people.append(Person(f"{role.capitalize()} {seen[role]}", LEVELS[role], a, b))
    if not 1 <= len(people) <= MAX_SHIFTS:
        raise ValueError(f"a roster needs between 1 and {MAX_SHIFTS} shifts")
    return people


def format_roster(people: list[Person]) -> str:
    names = {v: k for k, v in LEVELS.items()}
    return "; ".join(f"{names[p.level]} {clock(p.start)}-{clock(p.end)}" for p in people)


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Store(Strict):
    name: str = Field(min_length=1, max_length=40)
    open: Time
    close: Time
    floor_units: int = Field(ge=0, le=60000)
    cartons: int = Field(ge=0, le=400)
    truck_time: Time
    truck_days: int = Field(ge=0, le=5)
    orders_weekday: int = Field(ge=0, le=1000)
    orders_weekend: int = Field(ge=0, le=1000)
    sold_weekday: int = Field(ge=0, le=5000)
    sold_weekend: int = Field(ge=0, le=5000)
    stockroom_extra_pct: int = Field(ge=0, le=100)
    handhelds: int = Field(ge=0, le=12)
    wage: float = Field(ge=0, le=200)
    floor_quiet: int = Field(ge=0, le=12)
    floor_busy: int = Field(ge=0, le=12)
    busy_from: Time
    busy_to: Time
    earliest_start: Time
    shift_notice_days: int = Field(ge=0, le=60)
    carrier_am: Time
    carrier_pm: Time
    drift: float = Field(ge=0, le=5, description="accuracy points lost per day without a count")
    roster_weekday: str = Field(max_length=700)
    roster_weekend: str = Field(max_length=700)

    @model_validator(mode="after")
    def consistent(self) -> Store:
        if slot(self.close) - slot(self.open) < 8:
            raise ValueError("the store must be open for at least two hours")
        first = slot(self.earliest_start)
        for label, text in (("weekday", self.roster_weekday), ("weekend", self.roster_weekend)):
            try:
                people = parse_roster(text)
            except ValueError as e:
                raise ValueError(f"{label} {e}") from None
            early = [p for p in people if p.start < first]
            if early:
                raise ValueError(
                    f"{label} roster: {early[0].name} starts at {clock(early[0].start)}, "
                    f"before the earliest start allowed here ({self.earliest_start})"
                )
        return self


class Edge(Strict):
    anchor: Anchor
    minutes: int = Field(ge=-900, le=900, multiple_of=15)


class Step(Strict):
    id: str = Field(pattern=r"^[a-z0-9_]{1,24}$")
    name: str = Field(min_length=1, max_length=60)
    driver: Driver
    share: float = Field(default=1, ge=0, le=1)
    fixed_minutes: int = Field(default=0, ge=0, le=600)
    minutes_per_unit: float = Field(default=0, ge=0, le=60)
    carries: bool = False
    who: Level = "associate"
    handheld: bool = False
    crew_min: int = Field(default=1, ge=1, le=6)
    crew_max: int = Field(default=1, ge=1, le=6)
    start_from: Edge
    finish_by: Edge
    after: list[str] = Field(default_factory=list, max_length=14)
    needs: list[str] = Field(default_factory=list, max_length=14)
    days: Literal["every", "truck"] = "every"
    protected: bool = False
    keep: int = Field(default=5, ge=1, le=9)

    @model_validator(mode="after")
    def crew(self) -> Step:
        if self.crew_max < self.crew_min:
            raise ValueError(f"{self.name}: the largest crew is smaller than the smallest")
        return self


class Routine(Strict):
    name: str = Field(min_length=1, max_length=80)
    steps: list[Step] = Field(min_length=1, max_length=14)

    @model_validator(mode="after")
    def order(self) -> Routine:
        ids = [s.id for s in self.steps]
        if len(set(ids)) != len(ids):
            raise ValueError("two steps share an id")
        if "count" not in ids:
            raise ValueError("the routine needs its count step")
        left = {s.id: set(s.after) | set(s.needs) for s in self.steps}
        for i, before in left.items():
            if unknown := before - set(ids):
                raise ValueError(f"step {i} waits for {min(unknown)}, which does not exist")
        while ready := [i for i, before in left.items() if not before]:
            for i in ready:
                del left[i]
            for before in left.values():
                before.difference_update(ready)
        if left:
            raise ValueError("steps wait for each other in a circle: " + ", ".join(sorted(left)))
        return self


class Assumptions(Strict):
    accuracy_after_count: float = Field(default=98, ge=50, le=100)
    shorts_per_point: float = Field(default=0.9, ge=0, le=5)
    cost_per_short: float = Field(default=38, ge=0, le=500)
    lost_sale_share: float = Field(default=0.2, ge=0, le=1)
    margin_per_unit: float = Field(default=42, ge=0, le=1000)
    handheld_week: float = Field(default=35, ge=0, le=1000)
    handheld_days: int = Field(default=10, ge=0, le=90)
    training_week: float = Field(default=25, ge=0, le=1000)
    training_days: int = Field(default=7, ge=0, le=90)
    truck_slot_each: float = Field(default=45, ge=0, le=1000)
    truck_slot_days: int = Field(default=21, ge=0, le=90)
    change_hurdle: float = Field(default=50, ge=0, le=5000)


class Scenario(Strict):
    routine: Routine
    stores: list[Store] = Field(min_length=1, max_length=12)
    assumptions: Assumptions = Assumptions()
    hours_budget: float = Field(default=20, ge=0, le=500)
    live_within_days: int = Field(default=14, ge=0, le=120)

    @model_validator(mode="after")
    def unique(self) -> Scenario:
        names = [s.name.casefold() for s in self.stores]
        if len(set(names)) != len(names):
            raise ValueError("two stores share a name")
        return self


CSV_COLUMNS = list(Store.model_fields)


class CsvProblem(ValueError):
    def __init__(self, problems: list[str]):
        super().__init__("; ".join(problems))
        self.problems = problems


def stores_from_csv(text: str) -> list[Store]:
    first = text.lstrip("\ufeff").split("\n", 1)[0]
    # A copy from a spreadsheet arrives with tabs.
    reader = csv.DictReader(
        io.StringIO(text.lstrip("\ufeff").strip()), delimiter="\t" if "\t" in first else ","
    )
    header = [(h or "").strip() for h in reader.fieldnames or []]
    reader.fieldnames = header
    problems = [f"column '{c}' is missing" for c in CSV_COLUMNS if c not in header]
    if problems:
        raise CsvProblem(problems[:8])
    stores: list[Store] = []
    for n, row in enumerate(reader, 2):
        if len(stores) + len(problems) >= 13:
            break
        if not any((v or "").strip() for k, v in row.items() if k and isinstance(v, str)):
            continue
        try:
            stores.append(Store(**{c: (row[c] or "").strip() for c in CSV_COLUMNS}))
        except ValidationError as e:
            for err in e.errors()[:3]:
                where = f", {err['loc'][0]}" if err["loc"] else ""
                problems.append(f"line {n}{where}: {err['msg'].removeprefix('Value error, ')}")
    if not stores and not problems:
        problems = ["there is no store below the header line"]
    if len(stores) > 12:
        problems = ["at most 12 stores fit in one release"]
    names = [s.name.casefold() for s in stores]
    if len(set(names)) != len(names):
        problems.append("two stores share a name")
    if problems:
        raise CsvProblem(problems[:8])
    return stores


def stores_to_csv(stores: list[Store]) -> str:
    out = io.StringIO()
    w = csv.DictWriter(out, CSV_COLUMNS, lineterminator="\n")
    w.writeheader()
    for s in stores:
        w.writerow(s.model_dump())
    return out.getvalue()
