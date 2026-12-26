"""Reads the three pasted tables. A faulty cell is named with its table and line."""
import csv
import io

from pydantic import ValidationError

from .model import DAYS, WORKDAYS, Job, Person, Week, Window

KINDS = {"directive": "directive", "audit": "audit", "own": "own", "": "none", "none": "none"}
NEEDS = {
    "Jobs": ["id", "job", "system", "hours", "skill", "where", "due", "date set by", "after", "not with"],
    "People": ["name", "cleared for", "learning", *(d.lower() for d in WORKDAYS), "windows"],
    "Windows": ["day", "hours", "systems"],
}
LABEL = {"name": "job", "kind": "date set by", "can": "cleared for", "apart": "not with"}


class BadTable(ValueError):
    pass


def _rows(title: str, text: str):
    text = text.strip("\ufeff\r\n ")
    if not text:
        raise BadTable(f"{title}: the table is empty.")
    head = text.split("\n", 1)[0]
    reader = csv.reader(io.StringIO(text), delimiter="\t" if "\t" in head else ",")
    try:
        lines = [(reader.line_num, r) for r in reader]
    except csv.Error as e:
        raise BadTable(f"{title}, line {reader.line_num}: this line cannot be read as CSV.") from e
    names = [h.strip().lower() for h in lines[0][1]]
    lacks = [n for n in NEEDS[title] if n not in names]
    if lacks:
        raise BadTable(f"{title}, line 1: the column \"{lacks[0]}\" is missing. Needed: {', '.join(NEEDS[title])}.")
    for no, r in lines[1:]:
        if not any(c.strip() for c in r):
            continue
        if len(r) > len(names):
            raise BadTable(f"{title}, line {no}: {len(r)} cells, but the head has {len(names)}. Put a cell with a comma in quotes.")
        yield no, dict(zip(names, [c.strip() for c in r] + [""] * (len(names) - len(r)), strict=True))


def _many(cell: str) -> list[str]:
    return [x.strip() for x in cell.split(";") if x.strip()]


def _number(title, no, column, cell):
    try:
        return float(cell)
    except ValueError:
        raise BadTable(f"{title}, line {no}: \"{cell[:30]}\" in the column {column} is not a number.") from None


def _day(title, no, column, cell, more=()):
    got = cell[:3].title() if cell.lower() not in more else cell.lower()
    if got not in [*DAYS, *more]:
        raise BadTable(f"{title}, line {no}: \"{cell[:30]}\" in the column {column} is not one of {', '.join([*DAYS, *more])}.")
    return got


def _make(title, no, cls, **values):
    try:
        return cls(**values)
    except ValidationError as e:
        first = e.errors()[0]
        field = str(first["loc"][0])
        raise BadTable(f"{title}, line {no}: {LABEL.get(field, field) if cls is not Window else field}: {first['msg']}.") from e


def read_week(jobs: str, people: str, windows: str) -> Week:
    js, ps, ws = [], [], []
    for no, r in _rows("Jobs", jobs):
        kind = r["date set by"].lower()
        if kind not in KINDS:
            raise BadTable(f"Jobs, line {no}: \"{kind[:30]}\" in the column date set by is not one of directive, audit, own or empty.")
        due = _day("Jobs", no, "due", r["due"] or "later", ["later"])
        if due != "later" and KINDS[kind] == "none":
            kind = "own"  # a job with a due day has a date to hold
        js.append(_make("Jobs", no, Job, id=r["id"], name=r["job"], system=r["system"].lower(), hours=_number("Jobs", no, "hours", r["hours"]),
                        skill=r["skill"].lower(), where=r["where"].lower(), due=due,
                        kind=KINDS[kind], after=_many(r["after"]), apart=_many(r["not with"])))
    for no, r in _rows("People", people):
        ps.append(_make("People", no, Person, name=r["name"], can=_many(r["cleared for"].lower()), learning=_many(r["learning"].lower()),
                        hours=[_number("People", no, d, r[d.lower()] or "0") for d in WORKDAYS],
                        windows=_number("People", no, "windows", r["windows"] or "0")))
    for no, r in _rows("Windows", windows):
        ws.append(_make("Windows", no, Window, day=_day("Windows", no, "day", r["day"]), hours=_number("Windows", no, "hours", r["hours"]),
                        systems=_many(r["systems"].lower())))
    try:
        return Week(jobs=js, people=ps, windows=ws)
    except ValidationError as e:
        first = e.errors()[0]
        text = first["msg"].removeprefix("Value error, ")
        where = f"{str(first['loc'][0]).title()}: " if first["loc"] else ""
        raise BadTable(f"{where}{text[0].upper()}{text[1:]}.") from e
