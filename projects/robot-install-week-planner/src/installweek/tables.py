"""The team and the jobs as two tables that a spreadsheet can open. Every fault names its line."""

import csv
import io
import re

from pydantic import ValidationError

from .model import CHECKS, SKILLS, Policy, Territory

DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri")
PEOPLE_COLUMNS = ("name", "home", "manager", *SKILLS, "recent_hours", "off", "at")
JOB_COLUMNS = ("id", "site", "city", "work", "booked", "pin", "started", "ready_from", "due", "late_cost", "tasks",
               "checks", "trouble")


class TableError(ValueError):
    pass


def day_label(day: int) -> str:
    return DAYS[(day - 1) % 5] if day <= 5 else f"next {DAYS[(day - 1) % 5]}" if day <= 10 else f"day {day}"


def _day(text: str) -> int:
    m = re.fullmatch(r"(next\s+)?([a-z]{3})[a-z]*", text.strip().lower())
    if m and m[2].title() in DAYS:
        return DAYS.index(m[2].title()) + 1 + (5 if m[1] else 0)
    if text.strip().isdigit() and 1 <= int(text) <= 10:
        return int(text)
    raise TableError(f"{text.strip()!r} is no day; write Mon to Fri, next Mon to next Fri, or 1 to 10")


def _yes(text: str) -> bool:
    if text.lower() in ("yes", "y", "true", "1", "x"):
        return True
    if text.lower() in ("", "no", "n", "false", "0"):
        return False
    raise TableError(f"{text!r} should be yes or no")


def _number(text: str) -> float:
    try:
        return float(text.replace(",", "").replace("$", ""))
    except ValueError:
        raise TableError(f"{text!r} is not a number") from None


def _tasks(text: str) -> list[dict]:
    out = []
    for part in filter(None, (p.strip() for p in text.split(";"))):
        m = re.fullmatch(r"([a-z]+)\s*([1-3])\s*:\s*(\d+(?:\.\d+)?)(?:\s+(.*))?", part, re.IGNORECASE | re.DOTALL)
        if not m or m[1].lower() not in SKILLS:
            raise TableError(f"task {part[:40]!r} should read like 'plc3:1.5 what to do'; skills are {', '.join(SKILLS)}")
        out.append({"skill": m[1].lower(), "level": int(m[2]), "days": float(m[3]), "note": m[4] or ""})
    return out


def _checks(text: str) -> list[dict]:
    out = []
    for part in filter(None, (p.strip() for p in text.split(";"))):
        m = re.fullmatch(r"([a-z0-9]+)\s+(\d+(?:\.\d+)?)\s*/\s*(\d+(?:\.\d+)?)(?:\s+by\s+(.+))?", part, re.IGNORECASE)
        if not m or m[1].lower() not in CHECKS:
            raise TableError(f"check {part[:40]!r} should read like 'air 72/90 by Wed'; checks are {', '.join(CHECKS)}")
        out.append({"kind": m[1].lower(), "have": float(m[2]), "need": float(m[3]),
                    "fixed_by": _day(m[4]) if m[4] else None})
    return out


def _rows(text: str, what: str, needed: tuple[str, ...], known: tuple[str, ...]):
    text = text.lstrip("\ufeff").strip("\r\n")
    if not text.strip():
        raise TableError(f"{what}: the table is empty")
    first = text.split("\n", 1)[0]
    reader = csv.reader(io.StringIO(text), delimiter="\t" if "\t" in first else ",")
    try:
        head = [h.strip().lower().replace(" ", "_") for h in next(reader)]
        for column in needed:
            if column not in head:
                raise TableError(f"{what}, line 1: column {column!r} is missing")
        for column in head:
            if column not in known:
                raise TableError(f"{what}, line 1: column {column!r} is not known; known are {', '.join(known)}")
        for cells in reader:
            if not any(c.strip() for c in cells):
                continue
            if len(cells) > len(head):
                raise TableError(f"{what}, line {reader.line_num}: {len(cells)} cells, the header has {len(head)}")
            yield reader.line_num, {h: c.strip() for h, c in zip(head, cells, strict=False)}
    except csv.Error as e:
        raise TableError(f"{what}, line {reader.line_num}: {e}") from None


def _read(text, what, needed, known, convert):
    out = []
    for line, row in _rows(text, what, needed, known):
        try:
            item = {}
            for column, value in row.items():
                if column in convert:
                    if value or column in needed:
                        item[column] = convert[column](value)
                elif value or column in needed:
                    item[column] = value
            out.append((line, item))
        except TableError as e:
            raise TableError(f"{what}, line {line}: {e}") from None
    if not out:
        raise TableError(f"{what}: there is a header but no row")
    return out


def readable(e: ValidationError, lines: dict[str, list[int]] | None = None) -> str:
    """The first fault of a pydantic error in one plain sentence."""
    first = e.errors()[0]
    loc = [x for x in first["loc"] if x != "body"]
    msg = first["msg"].removeprefix("Value error, ")
    if len(loc) >= 2 and loc[0] in ("people", "jobs") and isinstance(loc[1], int):
        what = loc[0].title()
        where = f"line {lines[loc[0]][loc[1]]}" if lines else f"row {loc[1] + 1}"
        field = " ".join(str(x) for x in loc[2:])
        return f"{what}, {where}: {field}: {msg}"
    return ": ".join(filter(None, (" ".join(map(str, loc)), msg)))


def parse(people: str, jobs: str, policy: Policy | None) -> Territory:
    level = {s: lambda v: int(_number(v)) for s in SKILLS}
    team = _read(people, "People", ("name", "home"), PEOPLE_COLUMNS,
                 {**level, "manager": _yes, "recent_hours": _number,
                  "off": lambda v: [_day(d) for d in v.split(";") if d.strip()]})
    work = _read(jobs, "Jobs", ("id", "site", "city", "work", "due", "late_cost", "tasks"), JOB_COLUMNS,
                 {"started": _yes, "ready_from": _day, "due": _day, "late_cost": _number, "tasks": _tasks,
                  "checks": _checks})
    for _, p in team:
        p["skills"] = {s: p.pop(s) for s in SKILLS if s in p}
    try:
        return Territory(people=[p for _, p in team], jobs=[j for _, j in work],
                         policy=policy.model_dump() if policy else {})
    except ValidationError as e:
        raise TableError(readable(e, {"people": [n for n, _ in team], "jobs": [n for n, _ in work]})) from None


def _clean(text: str) -> str:
    return text.replace(";", ",").replace("\n", " ")


def to_tables(t: Territory) -> tuple[str, str]:
    def write(columns, rows):
        out = io.StringIO()
        w = csv.writer(out, lineterminator="\n")
        w.writerow(columns)
        w.writerows(rows)
        return out.getvalue()

    people = [[p.name, p.home, "yes" if p.manager else "", *(p.skills.get(s, "") for s in SKILLS),
               f"{p.recent_hours:g}", "; ".join(day_label(d) for d in p.off), p.at or ""] for p in t.people]
    jobs = [[j.id, j.site, j.city, j.work, j.booked or "", j.pin or "", "yes" if j.started else "",
             day_label(j.ready_from), day_label(j.due), f"{j.late_cost:g}",
             "; ".join(f"{k.skill}{k.level}:{k.days:g} {_clean(k.note)}".strip() for k in j.tasks),
             "; ".join(f"{c.kind} {c.have:g}/{c.need:g}" + (f" by {day_label(c.fixed_by)}" if c.fixed_by else "")
                       for c in j.checks), j.trouble.replace("\n", " ")] for j in t.jobs]
    return write(PEOPLE_COLUMNS, people), write(JOB_COLUMNS, jobs)
