"""Reads the five tables, from CSV or pasted from a spreadsheet, and names each fault by table and line."""
import csv
import io
import math
from dataclasses import dataclass, field
from datetime import date


@dataclass(frozen=True)
class Area:
    name: str
    repair_days: float
    always: bool


@dataclass(frozen=True)
class Change:
    id: str
    title: str
    area: str
    author: str
    agent: str
    minutes: int
    target: str
    release: bool


@dataclass(frozen=True)
class Person:
    name: str
    areas: list[str]
    hours: float


@dataclass(frozen=True)
class Review:
    id: str
    area: str
    version: str
    agent: str
    person: str
    minutes: int
    planned: int
    shipped: date
    defect: bool


@dataclass(frozen=True)
class TestRow:
    __test__ = False
    version: str
    area: str
    caught: int
    missed: int
    false_alarms: int


@dataclass
class Desk:
    areas: list[Area] = field(default_factory=list)
    changes: list[Change] = field(default_factory=list)
    people: list[Person] = field(default_factory=list)
    reviews: list[Review] = field(default_factory=list)
    tests: list[TestRow] = field(default_factory=list)


COLUMNS = {
    "areas": ["area", "repair_days", "always_a_person"],
    "changes": ["id", "title", "area", "author", "agent", "minutes", "release", "blocks_release"],
    "people": ["name", "areas", "hours"],
    "reviews": ["id", "area", "agent_version", "agent", "person", "minutes", "planned_minutes", "shipped", "defect"],
    "tests": ["version", "area", "caught", "missed", "false_alarms"],
}
MOST = {"areas": 20, "changes": 80, "people": 15, "reviews": 3000, "tests": 400}
LONGEST = 120


def _word(value: str, name: str, allowed: tuple[str, ...]) -> str:
    low = value.lower()
    if low not in allowed:
        raise ValueError(f"{name} must be {' or '.join(allowed)}, not \"{value}\"")
    return low


def _number(value: str, name: str, low: float, high: float) -> float:
    try:
        n = float(value)
    except ValueError:
        raise ValueError(f"{name} must be a number, not \"{value}\"") from None
    if not math.isfinite(n) or not low <= n <= high:
        raise ValueError(f"{name} must be from {low:g} to {high:g}, not {value}")
    return n


def _whole(value: str, name: str, low: int, high: int) -> int:
    n = _number(value, name, low, high)
    if n != int(n):
        raise ValueError(f"{name} must be a whole number, not {value}")
    return int(n)


def _date(value: str, name: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise ValueError(f"{name} must be a date like 2027-01-11, not \"{value}\"") from None


def _filled(value: str, name: str) -> str:
    if not value:
        raise ValueError(f"{name} is empty")
    return value


def _build(table: str, r: dict[str, str], areas: set[str]):
    def area(name: str) -> str:
        if name not in areas:
            raise ValueError(f"{name or 'an empty area'} is not in the areas table")
        return name

    if table == "areas":
        return Area(_filled(r["area"], "area"), _number(r["repair_days"], "repair_days", 0, 1000),
                    _word(r["always_a_person"], "always_a_person", ("yes", "no")) == "yes")
    if table == "changes":
        return Change(_filled(r["id"], "id"), _filled(r["title"], "title"), area(r["area"]), r["author"],
                      _word(r["agent"], "agent", ("pass", "flag")), _whole(r["minutes"], "minutes", 1, 2400), r["release"],
                      _word(r["blocks_release"], "blocks_release", ("yes", "no")) == "yes")
    if table == "people":
        return Person(_filled(r["name"], "name"), [area(a.strip()) for a in r["areas"].split(";")],
                      _number(r["hours"], "hours", 0, 60))
    if table == "reviews":
        return Review(r["id"], area(r["area"]), _filled(r["agent_version"], "agent_version"), _word(r["agent"], "agent", ("pass", "flag")),
                      _word(r["person"], "person", ("approve", "send back", "none")), _whole(r["minutes"], "minutes", 0, 2400),
                      _whole(r["planned_minutes"], "planned_minutes", 1, 2400), _date(r["shipped"], "shipped"),
                      _word(r["defect"], "defect", ("yes", "no")) == "yes")
    return TestRow(_filled(r["version"], "version"), area(r["area"]), _whole(r["caught"], "caught", 0, 1000),
                   _whole(r["missed"], "missed", 0, 1000), _whole(r["false_alarms"], "false_alarms", 0, 1000))


def _rows(table: str, text: str) -> tuple[list[tuple[int, dict[str, str]]], list[dict]]:
    text = text.lstrip("\ufeff")
    head = text.split("\n", 1)[0]
    reader = csv.reader(io.StringIO(text), delimiter="\t" if "\t" in head else ",")
    rows: list[tuple[int, dict[str, str]]] = []
    faults: list[dict] = []
    names: list[str] = []
    while True:
        try:
            cells = next(reader)
        except StopIteration:
            break
        except csv.Error:
            faults.append({"table": table, "line": reader.line_num, "text": "this line cannot be read as CSV"})
            break
        cells = [c.strip() for c in cells]
        if not any(cells):
            continue
        if not names:
            names = [c.lower() for c in cells]
            gone = [c for c in COLUMNS[table] if c not in names]
            if gone:
                return [], [{"table": table, "line": 1, "text": f"the column {gone[0]} is missing"}]
            continue
        if len(rows) == MOST[table]:
            faults.append({"table": table, "line": reader.line_num, "text": f"this table may have {MOST[table]} lines"})
            break
        if len(cells) != len(names):
            faults.append({"table": table, "line": reader.line_num,
                           "text": f"this line has {len(cells)} values and the first line names {len(names)}"})
        elif long := next((c for c in cells if len(c) > (600 if table == "people" else LONGEST)), None):
            faults.append({"table": table, "line": reader.line_num, "text": f"\"{long[:30]}...\" is too long"})
        else:
            rows.append((reader.line_num, dict(zip(names, cells, strict=True))))
    if not rows and not faults and table not in ("tests", "reviews"):
        faults.append({"table": table, "line": 1, "text": "this table is empty"})
    if not names and not faults:
        faults.append({"table": table, "line": 1, "text": "this table is empty; keep at least the line with the column names"})
    return rows, faults


def read(texts: dict[str, str]) -> tuple[Desk, list[dict]]:
    desk, faults, areas = Desk(), [], set()
    for table in COLUMNS:
        rows, bad = _rows(table, texts.get(table, ""))
        faults += bad
        seen: set[str] = set()
        for line, r in rows:
            try:
                item = _build(table, r, areas)
                key = {"areas": lambda x: x.name, "changes": lambda x: x.id, "people": lambda x: x.name}.get(table, lambda x: "")(item)
                if key and key in seen:
                    raise ValueError(f"{key} is there twice")
                seen.add(key)
                getattr(desk, table).append(item)
            except ValueError as e:
                faults.append({"table": table, "line": line, "text": str(e)})
        if table == "areas":
            areas = {a.name for a in desk.areas}
            if bad or not areas:
                return desk, faults
    return desk, faults[:20]
