"""Reads the two CSV files: merged changes and reviewers. Every bad line is reported by number."""
import csv
import io
import math
from dataclasses import dataclass
from datetime import date

CHANGE_COLUMNS = ("id", "team", "area", "risk", "author", "reviewer", "ai", "lines", "review_minutes", "merged", "failed")
REVIEWER_COLUMNS = ("reviewer", "team", "hours_per_week", "areas")
MAX_CHANGES, MAX_REVIEWERS, MAX_TEAMS, MAX_AREAS = 6000, 80, 10, 60
SHOWN_PROBLEMS = 8
FIRST_DAY, LAST_DAY = date(2000, 1, 1), date(2100, 1, 1)


@dataclass(frozen=True)
class Change:
    id: str
    team: str
    area: str
    risk: str
    author: str
    reviewer: str
    ai: bool
    lines: int
    review_minutes: float
    merged: date
    failed: bool
    cycle_hours: float | None


@dataclass(frozen=True)
class Reviewer:
    name: str
    team: str
    hours: float
    areas: tuple[str, ...]


class DataError(ValueError):
    def __init__(self, problems: list[str]):
        more = len(problems) - SHOWN_PROBLEMS
        self.problems = problems[:SHOWN_PROBLEMS] + ([f"and {more} more"] if more > 0 else [])
        super().__init__("; ".join(self.problems))


def _table(text: str, wanted: tuple[str, ...], what: str) -> tuple[list[tuple[int, dict[str, str]]], list[str]]:
    text = text.lstrip("\ufeff")
    try:
        text.encode()
    except UnicodeEncodeError:
        raise DataError([f"The {what} file has characters that cannot be read. Save it as UTF-8"]) from None
    if not text.strip():
        raise DataError([f"The {what} file is empty"])
    first = text.lstrip().splitlines()[0]
    delimiter = max(",;\t", key=first.count)
    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    try:
        lines = [(reader.line_num, [c.strip() for c in row]) for row in reader if any(c.strip() for c in row)]
    except csv.Error as e:
        raise DataError([f"The {what} file cannot be read as CSV: {e}"]) from None
    head = [h.lower().replace(" ", "_") for h in lines[0][1]]
    missing = [c for c in wanted if c not in head]
    if missing:
        raise DataError([f"The {what} file has a missing column: {', '.join(missing)}"])
    twice = [c for c in wanted if head.count(c) > 1]
    if twice:
        raise DataError([f"The {what} file has {', '.join(twice)} twice in its header"])
    if len(lines) == 1:
        raise DataError([f"The {what} file has no rows under its header"])
    short = [f"{what} line {n}: {len(row)} values for {len(head)} columns" for n, row in lines[1:] if len(row) != len(head)]
    return [(n, dict(zip(head, row, strict=True))) for n, row in lines[1:] if len(row) == len(head)], short


def _number(raw: str, top: float) -> float | None:
    try:
        value = float(raw)
    except ValueError:
        return None
    return value if math.isfinite(value) and 0 <= value <= top else None


def parse_changes(text: str) -> list[Change]:
    table, bad = _table(text, CHANGE_COLUMNS, "changes")
    if len(table) > MAX_CHANGES:
        raise DataError([f"{len(table)} changes is over the limit of {MAX_CHANGES}"])
    rows, seen = [], set()
    for n, r in table:
        def say(words: str, line: int = n) -> None:
            bad.append(f"changes line {line}: {words}")

        flags = {}
        for key in ("ai", "failed"):
            value = r[key].lower()
            if value not in ("yes", "no", "true", "false", "1", "0"):
                say(f"{key} must be yes or no, not '{r[key][:20]}'")
            flags[key] = value in ("yes", "true", "1")
        risk = r["risk"].lower()
        if risk not in ("low", "high"):
            say(f"risk must be low or high, not '{r['risk'][:20]}'")
        lines = int(r["lines"]) if r["lines"].isdecimal() and len(r["lines"]) < 8 else 0
        if not lines:
            say(f"lines must be a whole number above zero, not '{r['lines'][:20]}'")
        minutes = _number(r["review_minutes"], 10_000)
        if minutes is None:
            say(f"review_minutes must be a number from zero, not '{r['review_minutes'][:20]}'")
        cycle = None
        if r.get("cycle_hours"):
            cycle = _number(r["cycle_hours"], 100_000)
            if cycle is None:
                say(f"cycle_hours must be a number or left empty, not '{r['cycle_hours'][:20]}'")
        merged = None
        try:
            merged = date.fromisoformat(r["merged"][:10])
            if not FIRST_DAY <= merged <= LAST_DAY:
                say(f"merged must lie between {FIRST_DAY.year} and {LAST_DAY.year}, not '{r['merged'][:20]}'")
        except ValueError:
            say(f"merged must be a date like 2026-02-01, not '{r['merged'][:20]}'")
        for key in ("id", "team", "area"):
            if not 0 < len(r[key]) <= 60:
                say(f"{key} must have 1 to 60 characters")
        if r["id"] in seen:
            say(f"id {r['id'][:30]} appears twice")
        seen.add(r["id"])
        if not bad:
            rows.append(Change(r["id"], r["team"], r["area"], risk, r["author"][:60], r["reviewer"][:60], flags["ai"],
                               lines, minutes, merged, flags["failed"], cycle))
    if bad:
        raise DataError(bad)
    for what, count, top in (("teams", len({c.team for c in rows}), MAX_TEAMS),
                             ("code areas", len({(c.team, c.area) for c in rows}), MAX_AREAS)):
        if count > top:
            raise DataError([f"{count} {what} is over the limit of {top}"])
    return rows


def parse_reviewers(text: str) -> list[Reviewer]:
    table, bad = _table(text, REVIEWER_COLUMNS, "reviewers")
    if len(table) > MAX_REVIEWERS:
        raise DataError([f"{len(table)} reviewers is over the limit of {MAX_REVIEWERS}"])
    rows, seen = [], set()
    for n, r in table:
        hours = _number(r["hours_per_week"], 40)
        areas = tuple(dict.fromkeys(a.strip() for a in r["areas"].replace("|", ";").split(";") if a.strip()))
        if hours is None:
            bad.append(f"reviewers line {n}: hours_per_week must be from 0 to 40, not '{r['hours_per_week'][:20]}'")
        if not areas:
            bad.append(f"reviewers line {n}: name at least one area, separated by semicolons")
        if not 0 < len(r["reviewer"]) <= 60 or not 0 < len(r["team"]) <= 60:
            bad.append(f"reviewers line {n}: reviewer and team must have 1 to 60 characters")
        if r["reviewer"] in seen:
            bad.append(f"reviewers line {n}: {r['reviewer'][:30]} appears twice")
        seen.add(r["reviewer"])
        if not bad:
            rows.append(Reviewer(r["reviewer"], r["team"], math.floor(hours * 2) / 2, areas))
    if bad:
        raise DataError(bad)
    return rows
