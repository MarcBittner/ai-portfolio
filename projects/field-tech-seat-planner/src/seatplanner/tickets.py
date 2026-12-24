"""Reads a service desk export. A row that cannot be used is reported with its line number, never dropped in silence."""
import csv
import io
import re
from dataclasses import dataclass, field
from datetime import date, datetime
from statistics import median

from .model import PLAYBOOK, Office

ALIASES = {
    "id": ("ticket_id", "ticket id", "id", "ticket"),
    "office": ("office", "location", "site"),
    "category": ("category", "sub-category", "subcategory"),
    "opened": ("opened", "created time", "created", "created at", "opened at"),
    "priority": ("priority", "urgency"),
    "worked": ("worked", "resolved", "resolution type", "support type"),
    "minutes": ("minutes", "time tracked", "time spent", "hands-on minutes"),
}
FORMATS = ("%Y-%m-%d", "%m/%d/%Y", "%m/%d/%y")
MAX_ROWS = 20_000
# Service desks number priorities in opposite directions; 1 to 4 is read with 4 as the most urgent.
STOPPED = {"high": True, "urgent": True, "critical": True, "3": True, "4": True,
           "low": False, "medium": False, "normal": False, "1": False, "2": False}


@dataclass
class Ticket:
    office: str
    category: str
    day: int
    stopped: bool
    minutes: float


@dataclass
class Log:
    tickets: list[Ticket] = field(default_factory=list)
    rejected: list[dict] = field(default_factory=list)
    unknown: list[str] = field(default_factory=list)
    remote: int = 0
    filled: int = 0
    weeks: int = 1
    first: str = ""
    last: str = ""


def business_day(d: date) -> int:
    """Counts weekdays only; a weekend ticket belongs to the Monday after it."""
    week, weekday = divmod(d.toordinal() - 1, 7)
    return week * 5 + min(weekday, 5)


def read_date(text: str) -> date:
    first = re.split(r"[T ]", text.strip())[0]
    for f in FORMATS:
        try:
            return datetime.strptime(first, f).date()
        except ValueError:
            continue
    raise ValueError(f"date '{text[:30]}' is not like 2026-09-14 or 9/14/2026")


def read_minutes(text: str) -> float | None:
    t = text.strip().lower()
    if not t:
        return None
    if m := re.fullmatch(r"(\d+):(\d{2})(?::\d{2})?", t):
        value = int(m[1]) * 60 + int(m[2])
    elif m := re.fullmatch(r"(\d+(?:\.\d+)?)\s*(?:m|min|mins|minutes)?", t):
        value = float(m[1])
    else:
        raise ValueError(f"time '{text[:30]}' is not minutes or h:mm")
    if value > 2400:
        raise ValueError(f"time '{text[:30]}' is over 40 hours")
    return value


def columns(header: list[str], aliases: dict[str, tuple[str, ...]], optional: tuple[str, ...] = ()) -> dict[str, int]:
    if not any(h.strip() for h in header):
        raise ValueError("this is empty; the first line names the columns")
    clean = [h.strip().lstrip("\ufeff").lower() for h in header]
    found = {}
    for name, options in aliases.items():
        hit = next((clean.index(o) for o in options if o in clean), None)
        if hit is not None:
            found[name] = hit
        elif name not in optional:
            raise ValueError(f"no '{name}' column; accepted headers are: {', '.join(options)}")
    return found


def parse_tickets(text: str, offices: list[Office]) -> Log:
    reader = csv.reader(io.StringIO(text))
    try:
        cols = columns(next(reader, []), ALIASES)
        rows = [(reader.line_num, r) for r in reader if any(c.strip() for c in r)]
    except csv.Error as e:
        raise ValueError(f"not a readable CSV: {e}") from None
    if len(rows) > MAX_ROWS:
        raise ValueError(f"{len(rows):,} tickets; this demo reads up to {MAX_ROWS:,}")

    names = {o.office.lower(): o.office for o in offices}
    categories = {c.lower(): c for c in PLAYBOOK}
    log, seen, days, dates, blanks = Log(), set(), [], [], []
    unknown: dict[str, str] = {}
    for line, row in rows:
        try:
            if len(row) <= max(cols.values()):
                raise ValueError("fewer columns than the header")
            cell = {k: row[i].strip() for k, i in cols.items()}
            if not cell["id"]:
                raise ValueError("no ticket id")
            if cell["id"] in seen:
                raise ValueError(f"duplicate ticket id {cell['id'][:30]}")
            office = names.get(cell["office"].lower())
            if not office:
                raise ValueError(f"office '{cell['office'][:30]}' is not in the office list")
            opened, minutes = read_date(cell["opened"]), read_minutes(cell["minutes"])
            if not cell["category"]:
                raise ValueError("no category")
            worked = re.sub(r"[^a-z]", "", cell["worked"].lower())
            if worked not in ("onsite", "remote"):
                raise ValueError(f"'{cell['worked'][:30]}' is neither on site nor remote")
            stopped = STOPPED.get(cell["priority"].lower())
            if stopped is None:
                raise ValueError(f"priority '{cell['priority'][:30]}' is not Low, Medium, High, Urgent or Critical")
        except ValueError as e:
            log.rejected.append({"line": line, "reason": str(e)})
            continue
        seen.add(cell["id"])
        days.append(business_day(opened))
        dates.append(opened)
        if worked == "remote":
            log.remote += 1
            continue
        category = categories.get(cell["category"].lower())
        if not category:
            category = unknown.setdefault(cell["category"].lower(), cell["category"][:60])
        ticket = Ticket(office, category, days[-1], stopped, minutes or 0)
        if minutes is None:
            blanks.append(ticket)
        log.tickets.append(ticket)

    blank_ids = {id(t) for t in blanks}
    known: dict[str, list[float]] = {}
    for t in log.tickets:
        if id(t) not in blank_ids:
            known.setdefault(t.category, []).append(t.minutes)
    for t in blanks:
        t.minutes = median(known.get(t.category, [30]))
    log.filled, log.unknown = len(blanks), sorted(unknown.values())
    if days:
        log.weeks = max(days) // 5 - min(days) // 5 + 1
        log.first, log.last = min(dates).isoformat(), max(dates).isoformat()
    return log
