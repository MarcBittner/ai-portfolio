"""The reader's own page log and roster. Every rejected line is named with what is wrong with it."""

import csv
import io
import re
from datetime import UTC, date, datetime, timedelta

from .model import BOUNDARIES, KINDS, OUTCOMES, SEVERITIES, Page, Person

PAGE_COLUMNS = ("id", "fired_at", "alert", "boundary", "severity", "kind", "open_min", "outcome", "paged", "incident")
ROSTER_COLUMNS = ("name", "utc_offset", "cleared", "cleared_from", "leave")
MAX_PAGES, MAX_PEOPLE, MAX_DAYS, MAX_ALERTS = 3000, 30, 120, 60
NAME = re.compile(r"\w[\w .:/'’-]{0,59}")


class ParseError(ValueError):
    def __init__(self, errors: list[str]):
        super().__init__("; ".join(errors))
        self.errors = errors


def _rows(text: str, columns: tuple[str, ...], what: str):
    try:
        text.encode()
    except UnicodeEncodeError as exc:
        raise ParseError([f"{what}: not valid text"]) from exc
    reader = csv.reader(io.StringIO(text.lstrip("\ufeff").strip()))
    try:
        rows = list(reader)
    except csv.Error as exc:
        raise ParseError([f"{what}: not readable as CSV ({exc})"]) from exc
    if not rows:
        raise ParseError([f"{what}: empty"])
    header = [c.strip().lower() for c in rows[0]]
    missing = [c for c in columns if c not in header]
    if missing:
        raise ParseError([f"{what}: the header row is missing {', '.join(missing)}"])
    for number, row in enumerate(rows[1:], start=2):
        if not any(cell.strip() for cell in row):
            continue
        if len(row) != len(header):
            yield number, None
        else:
            yield number, {key: cell.strip() for key, cell in zip(header, row)}


def _day(text: str) -> date:
    try:
        day = date.fromisoformat(text.strip())
    except ValueError:
        day = None
    if day is None or not 2000 <= day.year <= 2100:
        raise ValueError(f"{text!r} is not a date such as 2027-01-18")
    return day


def _offset(text: str) -> float:
    try:
        offset = float(text)
    except ValueError:
        offset = float("nan")
    if not -12 <= offset <= 14:
        raise ValueError("utc_offset must be hours from -12 to 14, such as -8")
    return offset


def roster(text: str) -> list[Person]:
    people, errors = [], []
    for number, row in _rows(text, ROSTER_COLUMNS, "roster"):
        where = f"roster line {number}"
        if row is None:
            errors.append(f"{where}: wrong number of columns")
            continue
        try:
            if not NAME.fullmatch(row["name"]):
                raise ValueError("name must be 1 to 60 letters, digits, spaces or . _ : / ' -")
            offset = _offset(row["utc_offset"])
            cleared = row["cleared"].lower()
            if cleared not in ("yes", "no"):
                raise ValueError("cleared must be yes or no")
            cleared_from = _day(row["cleared_from"]) if row["cleared_from"] else None
            leave = []
            for span in filter(None, (s.strip() for s in row["leave"].split(";"))):
                first, _, last = span.partition("..")
                leave.append((_day(first), _day(last or first)))
                if leave[-1][1] < leave[-1][0]:
                    raise ValueError(f"leave {span} ends before it starts")
        except ValueError as exc:
            errors.append(f"{where}: {exc}")
            continue
        if any(p.name == row["name"] for p in people):
            errors.append(f"{where}: {row['name']} is listed twice")
            continue
        people.append(Person(row["name"], offset, cleared == "yes", cleared_from, tuple(leave)))
    if len(people) > MAX_PEOPLE:
        errors.append(f"roster: at most {MAX_PEOPLE} people")
    if not people and not errors:
        errors.append("roster: no people")
    if errors:
        raise ParseError(errors[:20])
    return people


def pages(text: str, people: list[Person]) -> list[Page]:
    known = {p.name for p in people}
    found: list[Page] = []
    errors, ids = [], set()
    for number, row in _rows(text, PAGE_COLUMNS, "page log"):
        where = f"page log line {number}"
        if row is None:
            errors.append(f"{where}: wrong number of columns")
            continue
        problems = []
        for column, allowed in (("boundary", BOUNDARIES), ("severity", SEVERITIES), ("kind", KINDS),
                                ("outcome", OUTCOMES)):
            row[column] = row[column].lower()
            if row[column] not in allowed:
                problems.append(f"{column} must be one of {', '.join(allowed)}")
        for column in ("id", "alert", "incident"):
            if (row[column] or column != "incident") and not NAME.fullmatch(row[column]):
                problems.append(f"{column} must be 1 to 60 letters, digits, spaces or . _ : / ' -")
        if row["id"] in ids:
            problems.append(f"id {row['id']} is used twice")
        if row["paged"] not in known:
            problems.append(f"{row['paged'] or 'paged'!r} is not in the roster")
        try:
            fired = datetime.fromisoformat(row["fired_at"])
            fired = fired.astimezone(UTC) if fired.tzinfo else fired.replace(tzinfo=UTC)
            if not 2000 <= fired.year <= 2100:
                raise ValueError
        except (ValueError, OverflowError):
            problems.append("fired_at must be a time such as 2026-12-01T03:15:00Z")
        try:
            open_min = int(row["open_min"])
            if not 0 <= open_min <= 10_080:
                raise ValueError
        except ValueError:
            problems.append("open_min must be whole minutes from 0 to 10080")
        if problems:
            errors.append(f"{where}: {'; '.join(problems)}")
            if len(errors) >= 20:
                break
            continue
        ids.add(row["id"])
        found.append(Page(row["id"], fired, row["alert"], row["boundary"], row["severity"], row["kind"], open_min,
                          row["outcome"], row["paged"], row["incident"]))
    if not errors:
        if not found:
            errors.append("page log: no pages")
        elif len(found) > MAX_PAGES:
            errors.append(f"page log: at most {MAX_PAGES} pages")
        elif max(p.fired_at for p in found) - min(p.fired_at for p in found) > timedelta(days=MAX_DAYS):
            errors.append(f"page log: at most {MAX_DAYS} days")
        elif len({(p.boundary, p.alert) for p in found}) > MAX_ALERTS:
            errors.append(f"page log: at most {MAX_ALERTS} different alerts")
    if errors:
        raise ParseError(errors)
    return found
