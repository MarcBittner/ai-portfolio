"""Reads the three tables a security lead already keeps: people, colleges and promised work."""
import csv
import io
import math
import re
from dataclasses import dataclass, field, replace
from datetime import date, datetime

from .days import WEEKS, Calendar
from .errors import InputError

RISKS = {"low": 1, "medium": 2, "high": 3}
SET_BY = ("incident", "law", "contract", "us")
FIXED = ("incident", "law")
LIMITS = {"people": 25, "colleges": 30, "work": 70}
COLUMNS = {
    "people": ["name", "role", "skills", "knows", "week 1", "week 2", "week 3", "week 4", "rate"],
    "colleges": ["college", "contact", "covers", "hours left", "rate", "notice days", "handover hours", "access days"],
    "work": ["id", "college", "work", "needs", "hours", "due", "set by", "can move to", "risk", "owner", "not by",
             "not before"],
}
MAY_BE_MISSING = {"rate", "can move to", "owner", "not by", "not before", "role", "contact"}


@dataclass(frozen=True)
class Person:
    name: str
    role: str
    skills: frozenset[str]
    knows: frozenset[str]
    week_hours: list[float]
    rate: float

    @property
    def outside(self) -> bool:
        return self.rate > 0


@dataclass(frozen=True)
class College:
    name: str
    contact: str
    covers: frozenset[str]
    hours_left: float
    rate: float
    notice_days: int
    handover_hours: float
    access_days: int


@dataclass(frozen=True)
class Item:
    id: str
    college: str
    work: str
    needs: str
    hours: float
    due: date
    set_by: str
    move_to: date | None
    risk: int
    owner: str
    not_by: frozenset[str]
    not_before: date | None

    def notice_by(self, book: "Book") -> date:
        """Last day on which the college can still be told that this date moves."""
        return Calendar.back(self.due, book.colleges[self.college].notice_days)

    def can_move(self, book: "Book") -> bool:
        if self.set_by in FIXED or self.move_to is None:
            return False
        return self.set_by == "us" or self.notice_by(book) >= book.calendar.starts_on


@dataclass
class Book:
    calendar: Calendar
    people: list[Person]
    colleges: dict[str, College]
    work: list[Item]
    warnings: list[str] = field(default_factory=list)

    def knows(self, item: Item, person: Person) -> bool:
        return item.college in person.knows or item.owner == person.name

    def handover(self, item: Item, person: Person) -> float:
        if item.owner == person.name or (not item.owner and item.college in person.knows):
            return 0.0
        return self.colleges[item.college].handover_hours

    def hours_for(self, item: Item, person: Person) -> float:
        return item.hours + self.handover(item, person)

    def start_for(self, item: Item, person: Person) -> int:
        wait = 0 if self.knows(item, person) else self.colleges[item.college].access_days
        return max(self.calendar.begin(item.not_before), wait)


class _Reader:
    """Turns pasted text into rows and collects every fault, so that the reader can mend them in one go."""

    def __init__(self):
        self.problems: list[str] = []

    def rows(self, table: str, text: str) -> list[dict[str, str]]:
        lines = text.strip("\ufeff\r\n ").splitlines()
        if not lines:
            self.problems.append(f"{table}: the table is empty.")
            return []
        delimiter = max("\t,", key=lines[0].count)
        try:
            grid = list(csv.reader(io.StringIO("\n".join(lines)), delimiter=delimiter))
        except csv.Error:
            self.problems.append(f"{table}: this cannot be read as a table. One cell is far too long.")
            return []
        head = [h.strip().lower() for h in grid[0]]
        missing = [c for c in COLUMNS[table] if c not in head and c not in MAY_BE_MISSING]
        if missing:
            self.problems.append(f"{table}: the first row must name the columns. Missing: {', '.join(missing)}.")
            return []
        out = []
        for n, cells in enumerate(grid[1:], start=2):
            if not any(c.strip() for c in cells):
                continue
            if len(cells) > len(head):
                self.problems.append(f"{table}, row {n}: {len(cells)} cells but {len(head)} columns. "
                                     "Put quotes around text that holds a comma.")
                continue
            row = {c: "" for c in COLUMNS[table]}
            row.update({h: c.strip() for h, c in zip(head, cells, strict=False)})
            out.append({**row, "_at": f"{table}, row {n}"})
        if not out:
            self.problems.append(f"{table}: there are no rows under the column names.")
        if len(out) > LIMITS[table]:
            self.problems.append(f"{table}: {len(out)} rows, and the most is {LIMITS[table]}.")
            return []
        return out

    def number(self, row, column, low=0.0, high=10_000.0, empty=None, whole=False) -> float:
        text = row[column].replace("$", "")
        if not text and empty is not None:
            return empty
        try:
            value = float(text)
        except ValueError:
            value = math.nan
        if not low <= value <= high or (whole and value != int(value)):
            kind = "a whole number" if whole else "a number"
            self.problems.append(f"{row['_at']}: {column} must be {kind} from {low:g} to {high:g}, not '{row[column]}'.")
            return low
        return value

    def date(self, row, column, needed=False) -> date | None:
        text = row[column]
        if not text and not needed:
            return None
        for form in ("%Y-%m-%d", "%m/%d/%Y"):
            try:
                return datetime.strptime(text, form).date()
            except ValueError:
                pass
        self.problems.append(f"{row['_at']}: {column} must be a date like 2026-10-09 or 10/9/2026, not '{text}'.")
        return None

    def one_of(self, row, column, allowed) -> str:
        value = row[column].lower()
        if value not in allowed:
            self.problems.append(f"{row['_at']}: {column} must be {', '.join(allowed)}, not '{row[column]}'.")
            return next(iter(allowed))
        return value

    def text(self, row, column) -> str:
        if not row[column]:
            self.problems.append(f"{row['_at']}: {column} is empty.")
        return row[column][:160]

    def unique(self, rows, column):
        seen = set()
        for row in rows:
            if row[column] in seen:
                self.problems.append(f"{row['_at']}: {column} '{row[column]}' is there twice.")
            seen.add(row[column])


def _names(text: str) -> frozenset[str]:
    return frozenset(" ".join(t.split()) for t in re.split(r"[;|]", text) if t.strip())


def _skills(text: str) -> frozenset[str]:
    return frozenset(s.lower() for s in _names(text))


def parse_book(starts_on: str, people: str, colleges: str, work: str) -> Book:
    read = _Reader()
    try:
        monday = date.fromisoformat(starts_on)
    except ValueError:
        raise InputError("The week must start on a date like 2026-10-05.") from None
    if monday.weekday() != 0 or not 2000 <= monday.year <= 2100:
        raise InputError("The week must start on a Monday between 2000 and 2100.")
    calendar = Calendar(monday)

    rows = {"people": read.rows("people", people), "colleges": read.rows("colleges", colleges),
            "work": read.rows("work", work)}
    read.unique(rows["people"], "name")
    read.unique(rows["colleges"], "college")
    read.unique(rows["work"], "id")

    team = [Person(read.text(r, "name"), r["role"], _skills(read.text(r, "skills")), _names(r["knows"]),
                   [read.number(r, f"week {n}", high=80) for n in range(1, WEEKS + 1)],
                   read.number(r, "rate", empty=0.0)) for r in rows["people"]]
    clients = {r["college"]: College(read.text(r, "college"), r["contact"] or "the college", _skills(r["covers"]),
                                     read.number(r, "hours left"), read.number(r, "rate", empty=0.0),
                                     int(read.number(r, "notice days", high=60, whole=True)),
                                     read.number(r, "handover hours", high=200),
                                     int(read.number(r, "access days", high=60, whole=True)))
               for r in rows["colleges"]}
    names = {p.name for p in team}
    for p, r in zip(team, rows["people"], strict=True):
        for unknown in sorted(p.knows - set(clients)):
            read.problems.append(f"{r['_at']}: knows '{unknown}', which is not in the colleges table.")

    items, later = [], []
    for r in rows["work"]:
        item = Item(read.text(r, "id"), read.text(r, "college"), read.text(r, "work"), read.text(r, "needs").lower(),
                    read.number(r, "hours", low=0.25, high=600), read.date(r, "due", needed=True) or monday,
                    read.one_of(r, "set by", SET_BY), read.date(r, "can move to"),
                    RISKS[read.one_of(r, "risk", RISKS)], r["owner"], _names(r["not by"]), read.date(r, "not before"))
        if item.college and item.college not in clients:
            read.problems.append(f"{r['_at']}: college '{item.college}' is not in the colleges table.")
        for who in ({item.owner} - {""}) | item.not_by:
            if who not in names:
                read.problems.append(f"{r['_at']}: '{who}' is not in the people table.")
        if item.due < monday:
            read.problems.append(f"{r['_at']}: due {item.due} is before the week starts. "
                                 "Give the date you now work towards.")
        if item.move_to and item.move_to <= item.due:
            read.problems.append(f"{r['_at']}: can move to {item.move_to} is not after the due date {item.due}.")
        if item.due.weekday() > 4:
            item = replace(item, due=Calendar.back(item.due, 0))
        (later if (item.due - monday).days >= WEEKS * 7 else items).append(item)
    if read.problems:
        more = len(read.problems) - 8
        raise InputError(*read.problems[:8], *([f"And {more} more."] if more > 0 else []))
    if not items:
        raise InputError("work: nothing is due in the four weeks from the start date.")

    book = Book(calendar, team, clients, items)
    if later:
        book.warnings.append(f"Left out, due after these four weeks: {', '.join(i.id for i in later)}.")
    can = frozenset().union(*(p.skills for p in team))
    for skill in sorted({i.needs for i in items} - can):
        book.warnings.append(f"Nobody in the people table has the skill '{skill}'.")
    return book
