"""The four tables a visitor can edit. Every fault names the table and the line."""

import csv
import io
from dataclasses import dataclass
from datetime import UTC, datetime, time, timedelta
from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo

KINDS = ["device", "access", "app", "new app"]
IMPACT = {"blocked": 1.0, "slowed": 1 / 3, "waits": 0.0}
COSTS = {
    "desk": "Outside desk for European mornings",
    "hire": "Specialist hired in London",
    "team": "Own on-call rota",
    "vendor": "Outside night line",
}
COLUMNS = {
    "tickets": ["id", "opened", "site", "what", "kind", "impact", "people", "minutes", "donor_records", "rating"],
    "team": ["name", "zone", "start", "end", "skills", "donor_records", "on_call"],
    "sites": ["site", "zone", "staff", "day_start", "day_end"],
    "costs": ["item", "per_year"],
}
MAX_ROWS = {"tickets": 400, "team": 12, "sites": 8, "costs": 4}
MAX_DAYS = 62
MAX_SHIFT = timedelta(hours=11)
RESERVED = {"outside desk", "london specialist", "outside night line"}


class TableError(ValueError):
    def __init__(self, table: str, line: int, message: str):
        super().__init__(message)
        self.table, self.line, self.message = table, line, message


@dataclass(frozen=True)
class Site:
    name: str
    zone: str
    staff: int
    start: time
    end: time


@dataclass(frozen=True)
class Person:
    name: str
    zone: str
    start: time
    end: time
    skills: frozenset[str]
    donor: bool
    on_call: bool


@dataclass(frozen=True)
class Ticket:
    id: str
    opened: datetime
    site: str
    what: str
    kind: str
    impact: str
    people: int
    minutes: int
    donor: bool
    rating: int | None


@dataclass(frozen=True)
class Data:
    sites: dict[str, Site]
    team: list[Person]
    tickets: list[Ticket]
    costs: dict[str, float]
    first: datetime
    weeks: float


@lru_cache(maxsize=1)
def sample_tables() -> dict[str, str]:
    folder = Path(__file__).parent / "sample"
    return {name: (folder / f"{name}.csv").read_text("utf8") for name in COLUMNS}


def _rows(table: str, text: str):
    want = COLUMNS[table]
    reader = csv.reader(io.StringIO(text.lstrip("\ufeff")), strict=True)
    try:
        head = [h.strip().lower() for h in next(reader, [])]
        if missing := [c for c in want if c not in head]:
            raise TableError(table, 1, f"The first line must name these columns: {', '.join(want)}. "
                                       f"Missing: {', '.join(missing)}.")
        count = 0
        for cells in reader:
            if not any(c.strip() for c in cells):
                continue
            count += 1
            line = reader.line_num
            if count > MAX_ROWS[table]:
                raise TableError(table, line, f"At most {MAX_ROWS[table]} rows fit in this table.")
            if len(cells) != len(head):
                raise TableError(table, line, f"This line has {len(cells)} cells, the first line has {len(head)}. "
                                              "Put a text that holds a comma between double quotes.")
            yield line, dict(zip(head, (c.strip() for c in cells), strict=True))
        if not count:
            raise TableError(table, 1, "This table has no rows.")
    except csv.Error as e:
        raise TableError(table, reader.line_num, f"This line cannot be read as CSV: {e}.") from None


class _Row:
    def __init__(self, table: str, line: int, cells: dict[str, str]):
        self.table, self.line, self.cells = table, line, cells

    def fail(self, message: str):
        raise TableError(self.table, self.line, message)

    def text(self, column: str, limit: int = 80) -> str:
        value = self.cells[column]
        if not value:
            self.fail(f"{column} is empty.")
        if len(value) > limit:
            self.fail(f"{column} is longer than {limit} characters.")
        return value

    def one_of(self, column: str, allowed) -> str:
        value = self.cells[column].lower()
        if value not in allowed:
            self.fail(f'"{value[:40]}" in {column} must be one of: {", ".join(allowed)}.')
        return value

    def yes(self, column: str) -> bool:
        return self.one_of(column, ["yes", "no"]) == "yes"

    def whole(self, column: str, low: int, high: int) -> int:
        value = self.cells[column]
        if not value.isascii() or not value.isdigit() or not low <= int(value[:12]) <= high:
            self.fail(f'"{value[:40]}" in {column} must be a whole number from {low} to {high}.')
        return int(value)

    def clock(self, column: str) -> time:
        try:
            return datetime.strptime(self.cells[column], "%H:%M").time()
        except ValueError:
            self.fail(f'"{self.cells[column][:40]}" in {column} must be a time such as 09:00.')

    def zone(self) -> str:
        name = self.cells["zone"]
        try:
            if "/" not in name:
                raise ValueError
            ZoneInfo(name)
        except (ValueError, OSError, KeyError):
            self.fail(f'"{name[:40]}" is not a time zone such as Europe/London.')
        return name

    def span(self, start: str, end: str) -> tuple[time, time]:
        a, b = self.clock(start), self.clock(end)
        if a >= b:
            self.fail(f"{end} must be later than {start} on the same day.")
        return a, b


def load(tables: dict[str, str]) -> Data:
    sites: dict[str, Site] = {}
    for line, cells in _rows("sites", tables["sites"]):
        r = _Row("sites", line, cells)
        name = r.text("site", 40)
        if name in sites:
            r.fail(f'"{name}" is listed twice.')
        sites[name] = Site(name, r.zone(), r.whole("staff", 1, 100_000), *r.span("day_start", "day_end"))

    team: list[Person] = []
    for line, cells in _rows("team", tables["team"]):
        r = _Row("team", line, cells)
        name = r.text("name", 40)
        if any(p.name == name for p in team):
            r.fail(f'"{name}" is listed twice.')
        if name.lower() in RESERVED:
            r.fail(f'"{name}" is already used by an option you can buy. Give this person another name.')
        start, end = r.span("start", "end")
        if timedelta(hours=end.hour - start.hour, minutes=end.minute - start.minute) > MAX_SHIFT:
            r.fail("A shift may last at most 11 hours.")
        skills = frozenset(s.strip().lower() for s in cells["skills"].split("/"))
        if not skills <= {"device", "access", "app"}:
            r.fail("skills must be device, access or app, parted by a slash.")
        team.append(Person(name, r.zone(), start, end, skills, r.yes("donor_records"), r.yes("on_call")))

    tickets: list[Ticket] = []
    for line, cells in _rows("tickets", tables["tickets"]):
        r = _Row("tickets", line, cells)
        ident = r.text("id", 20)
        if any(t.id == ident for t in tickets):
            r.fail(f'The id "{ident}" is used twice.')
        site = r.text("site", 40)
        if site not in sites:
            r.fail(f'"{site}" is not in the sites table.')
        try:
            local = datetime.strptime(cells["opened"], "%Y-%m-%d %H:%M")
        except ValueError:
            r.fail(f'"{cells["opened"][:40]}" in opened must look like 2026-03-03 10:00, in the time of the site.')
        if not 2000 <= local.year <= 2100:
            r.fail("opened must be a year from 2000 to 2100.")
        rating = r.whole("rating", 1, 5) if cells["rating"] else None
        tickets.append(Ticket(ident, local.replace(tzinfo=ZoneInfo(sites[site].zone)).astimezone(UTC), site,
                              r.text("what", 120), r.one_of("kind", KINDS), r.one_of("impact", list(IMPACT)),
                              r.whole("people", 1, 100_000), r.whole("minutes", 1, 2400), r.yes("donor_records"),
                              rating))
    first, last = min(t.opened for t in tickets), max(t.opened for t in tickets)
    if last - first > timedelta(days=MAX_DAYS):
        raise TableError("tickets", 1, f"The tickets may span at most {MAX_DAYS} days.")

    costs: dict[str, float] = {}
    for line, cells in _rows("costs", tables["costs"]):
        r = _Row("costs", line, cells)
        item = r.one_of("item", [c.lower() for c in COSTS.values()])
        costs[next(k for k, v in COSTS.items() if v.lower() == item)] = r.whole("per_year", 0, 100_000_000)
    if missing := [v for k, v in COSTS.items() if k not in costs]:
        raise TableError("costs", 1, f"A line is missing: {missing[0]}.")
    days = ((last.date() - first.date()).days + 1)
    working = sum((first + timedelta(days=n)).weekday() < 5 for n in range(days))
    return Data(sites, team, tickets, costs, first, max(1, working) / 5)
