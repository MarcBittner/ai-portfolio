"""The input: one week of events, one roster, the rules, and last month's incidents."""
import csv
import io
from datetime import date
from typing import Annotated, Literal

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    ValidationError,
    field_validator,
    model_validator,
)

DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
City = Literal["Los Angeles", "London"]
Role = Literal["desk", "network", "lead"]
ShiftName = Literal["noon", "late", "later", "early", "on_call", "rest"]


def minutes(clock: str) -> int:
    return int(clock[:2]) * 60 + int(clock[3:])


def _half_hour(v: str) -> str:
    if v[3:] not in ("00", "30"):
        raise ValueError("a shift starts and ends on the hour or half hour, such as 08:30")
    return v


Clock = Annotated[str, Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")]
ShiftClock = Annotated[Clock, AfterValidator(_half_hour)]
Day = Annotated[int, Field(ge=0, le=6)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Event(Strict):
    day: Day
    name: str = Field(min_length=1, max_length=60)
    site: str = Field(min_length=1, max_length=60)
    city: City
    doors: Clock
    start: Clock
    end: Clock
    people: int = Field(ge=1, le=200_000)


class Person(Strict):
    id: str = Field(min_length=1, max_length=40)
    team: Role
    city: City
    days: list[Day] = Field(max_length=7)
    start: ShiftClock
    end: ShiftClock
    rate: float = Field(ge=0, le=1000, allow_inf_nan=False)
    movable: bool = True

    @model_validator(mode="after")
    def _length(self):
        self.days = sorted(set(self.days))
        if self.start == self.end:
            raise ValueError("the shift starts and ends at the same time")
        return self


class Incident(Strict):
    title: str = Field(min_length=1, max_length=120)
    day: Day
    time: Clock
    city: City
    needs: list[Role] = Field(min_length=1, max_length=3)
    minutes: int = Field(ge=1, le=1440)


class Settings(Strict):
    budget: float = Field(2600, ge=0, le=1_000_000, allow_inf_nan=False)
    max_late_nights: int = Field(3, ge=0, le=7)
    min_rest: int = Field(11, ge=0, le=16)
    evening_premium: float = Field(25, ge=0, le=300, allow_inf_nan=False)
    overtime_rate: float = Field(150, ge=100, le=400, allow_inf_nan=False)
    call_fee: float = Field(180, ge=0, le=5000, allow_inf_nan=False)
    change_worth: int = Field(5000, ge=0, le=10_000_000)
    overnight_staff: int = Field(400, ge=0, le=200_000)
    office_staff_la: int = Field(2600, ge=0, le=200_000)
    office_staff_london: int = Field(900, ge=0, le=200_000)


class Absence(Strict):
    person: str = Field(max_length=40)
    day: Day
    days: int = Field(1, ge=1, le=7)


class Move(Strict):
    person: str = Field(max_length=40)
    day: Day
    shift: ShiftName


class Scenario(Strict):
    week: date
    events: list[Event] = Field(max_length=40)
    people: list[Person] = Field(max_length=40)
    incidents: list[Incident] = Field([], max_length=100)
    settings: Settings = Settings()
    absences: list[Absence] = Field([], max_length=10)

    @field_validator("week")
    @classmethod
    def _monday(cls, v: date) -> date:
        if v.weekday() != 0:
            raise ValueError("the week must start on a Monday")
        if not 2000 <= v.year <= 2099:
            raise ValueError("the week must be between 2000 and 2099")
        return v

    @model_validator(mode="after")
    def _known(self):
        ids = [p.id for p in self.people]
        double = next((i for i in ids if ids.count(i) > 1), None)
        if double:
            raise ValueError(f"{double} is in the roster twice")
        for a in self.absences:
            if a.person not in ids:
                raise ValueError(f"{a.person} is not in the roster")
        return self


class InputError(ValueError):
    """Wrong input, said in words the reader can act on."""


def say(e: ValidationError) -> str:
    err = e.errors()[0]
    words = err["msg"].removeprefix("Value error, ")
    where = [str(x + 1) if isinstance(x, int) else str(x) for x in err["loc"] if x != "scenario"]
    if err["type"] == "literal_error":
        words = "use " + err["ctx"]["expected"]
    elif err["type"] == "string_pattern_mismatch":
        words = "write the time as 18:30"
    elif err["type"] == "string_too_long":
        words = f"this is too long, use at most {err['ctx']['max_length']} characters"
    elif err["type"] == "too_long":
        words = f"there are too many, use at most {err['ctx']['max_length']}"
    return f"{' '.join(where)}: {words}" if where else words


EVENT_COLS = ["day", "name", "site", "city", "doors", "start", "end", "people"]
PEOPLE_COLS = ["id", "team", "city", "days", "start", "end", "rate", "movable"]
INCIDENT_COLS = ["title", "day", "time", "city", "needs", "minutes"]


def _day(text: str) -> int:
    key = text.strip()[:3].title()
    if key not in DAYS:
        raise ValueError(f'"{text[:20]}" is not a day, use {", ".join(DAYS)}')
    return DAYS.index(key)


def _yes(text: str) -> bool:
    if text.lower() not in ("yes", "no"):
        raise ValueError("movable must be yes or no")
    return text.lower() == "yes"


def _read(label: str, text: str, cols: list[str], cls, convert) -> list:
    text = text.strip()
    tab = "\t" in text.split("\n")[0]  # cells copied from a spreadsheet arrive with tabs
    reader = csv.DictReader(io.StringIO(text), delimiter="\t" if tab else ",", skipinitialspace=not tab)
    head = [(h or "").strip().lower() for h in (reader.fieldnames or [])]
    missing = [c for c in cols if c not in head]
    if missing:
        raise InputError(f"{label}: the first line must name the columns. Missing: {', '.join(missing)}.")
    reader.fieldnames = head
    out = []
    try:
        for row in reader:
            row = {c: (row.get(c) or "").strip() for c in cols}
            try:
                out.append(cls(**{**row, **convert(row)}))
            except ValidationError as e:
                raise InputError(f"{label}, line {reader.line_num}: {say(e)}.") from e
            except ValueError as e:
                raise InputError(f"{label}, line {reader.line_num}: {e}.") from e
    except csv.Error as e:
        raise InputError(f"{label}, line {reader.line_num}: this line cannot be read as a table.") from e
    return out


def read_tables(events: str, people: str, incidents: str) -> dict:
    return {
        "events": _read("Events", events, EVENT_COLS, Event, lambda r: {"day": _day(r["day"])}),
        "people": _read("Roster", people, PEOPLE_COLS, Person,
                        lambda r: {"days": [_day(d) for d in r["days"].split()], "movable": _yes(r["movable"])}),
        "incidents": _read("Incidents", incidents, INCIDENT_COLS, Incident,
                           lambda r: {"day": _day(r["day"]), "needs": r["needs"].split()}),
    }


def write_tables(s: Scenario) -> dict:
    def table(cols, rows):
        out = io.StringIO()
        w = csv.writer(out, lineterminator="\n")
        w.writerow(cols)
        for r in rows:
            d = r.model_dump()
            if "day" in d:
                d["day"] = DAYS[d["day"]]
            if "days" in d:
                d["days"] = " ".join(DAYS[x] for x in d["days"])
                d["movable"] = "yes" if d["movable"] else "no"
                d["rate"] = f"{d['rate']:g}"
            if "needs" in d:
                d["needs"] = " ".join(d["needs"])
            w.writerow([d[c] for c in cols])
        return out.getvalue()

    return {"events": table(EVENT_COLS, s.events), "people": table(PEOPLE_COLS, s.people),
            "incidents": table(INCIDENT_COLS, s.incidents)}
