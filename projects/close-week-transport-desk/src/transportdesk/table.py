"""The queue, production and team as tables a spreadsheet or a transport list can be pasted into."""

import csv
import io

from pydantic import BaseModel, ValidationError

from .models import MAX_QUEUE, Calendar, Desk, Imported, Person, Transport

LISTS = {"objects", "uses"}
TABLES: dict[str, type[BaseModel]] = {"queue": Transport, "production": Imported, "team": Person}
PLAIN = {
    "missing": "is missing", "too_short": "is empty", "string_too_short": "is empty", "greater_than_equal": "must not be negative",
    "less_than_equal": "is too large", "string_too_long": "is too long", "too_long": "has too many entries",
    "literal_error": "must be passed, open or failed", "int_parsing": "must be a whole number", "bool_parsing": "must be yes or no",
}


class BadTable(ValueError):
    pass


def plain(error: dict) -> str:
    kind = error["type"]
    if kind == "value_error":
        return str(error["ctx"]["error"])
    if kind.startswith(("datetime", "date")):
        return "must be a date like 2026-09-28" + (" 14:00" if kind.startswith("datetime") else "")
    return PLAIN.get(kind, "is not valid")


def read(name: str, text: str) -> list[BaseModel]:
    model = TABLES[name]
    lines = text.lstrip("\ufeff").strip("\r\n")
    if not lines.strip():
        if name == "production":
            return []
        raise BadTable(f"The {name} is empty.")
    head = lines.splitlines()[0]
    reader = csv.DictReader(io.StringIO(lines), delimiter=max(";\t,", key=head.count), restkey="_more", restval="")
    reader.fieldnames = [(f or "").strip().lower() for f in reader.fieldnames or []]
    for column, field in model.model_fields.items():
        if field.is_required() and column not in reader.fieldnames:
            raise BadTable(f"The {name} has no column {column!r}.")
    unknown = next((f for f in reader.fieldnames if f not in model.model_fields), None)
    if unknown is not None:
        raise BadTable(f"The {name} has a column {unknown!r} that the desk does not know.")
    out = []
    try:
        for r in reader:
            where = f"The {name}, line {reader.line_num}"
            if r.pop("_more", None):
                raise BadTable(f"{where}: more cells than columns.")
            values = {k: v.split() if k in LISTS else v.strip() for k, v in r.items() if v.strip()}
            if not values:
                continue
            try:
                out.append(model(**values))
            except ValidationError as e:
                err = e.errors()[0]
                raise BadTable(f"{where}: {err['loc'][0]} {plain(err)}.") from None
    except csv.Error:
        raise BadTable(f"The {name} could not be read as a table.") from None
    if name == "queue" and len(out) > MAX_QUEUE:
        raise BadTable(f"The queue holds at most {MAX_QUEUE} transports. Leave out those that cannot go this week.")
    return out


def from_text(calendar: Calendar, queue: str, production: str, team: str) -> Desk:
    parts = {n: read(n, t) for n, t in (("queue", queue), ("production", production), ("team", team))}
    try:
        return Desk(calendar=calendar, **parts)
    except ValidationError as e:
        err = e.errors()[0]
        where = f"The {err['loc'][0]} " if err["loc"] else ""
        text = where + plain(err)
        raise BadTable(text[0].upper() + text[1:] + ".") from None


def cell(v) -> str:
    if v is None:
        return ""
    if isinstance(v, bool):
        return "yes" if v else "no"
    if isinstance(v, list):
        return " ".join(v)
    return v.isoformat(" ", "minutes") if hasattr(v, "hour") else str(v)


def to_text(desk: Desk) -> dict[str, str]:
    out = {}
    for name, model in TABLES.items():
        buf = io.StringIO()
        w = csv.writer(buf, delimiter=";", lineterminator="\n")
        w.writerow(model.model_fields)
        w.writerows([cell(getattr(x, f)) for f in model.model_fields] for x in getattr(desk, name))
        out[name] = buf.getvalue()
    return out
