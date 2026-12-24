"""Requests as a table: one row per option, so a spreadsheet can hold them."""
import csv
import io
import re

from pydantic import ValidationError

from .model import MAX_ITEMS, SKILLS, Item, check_references

WORDS = ["request", "asked by", "due month", "needs", "agreement month", "option", "work months", "once", "per month",
         "hours back", "health data"]
COLUMNS = [*WORDS, *SKILLS, *(f"upkeep {s}" for s in SKILLS)]
MAX_CHARS = 200_000


class TableError(ValueError):
    pass


def _number(row: dict, column: str, line: int, default=0.0):
    text = row[column].replace(" ", "").lstrip("$")
    if not text:
        return default
    if re.fullmatch(r"-?\d{1,3}(,\d{3})+(\.\d+)?", text):
        text = text.replace(",", "")
    if not re.fullmatch(r"-?\d+(\.\d+)?", text):
        raise TableError(f"Row {line}: “{row[column][:40]}” in “{column}” is not a number.")
    return float(text)


def _whole(row, column, line):
    n = _number(row, column, line, None)
    if n is not None and n != int(n):
        raise TableError(f"Row {line}: “{column}” must be a whole number.")
    return None if n is None else int(n)


def read_items(text: str) -> list[Item]:
    if len(text) > MAX_CHARS:
        raise TableError("The table is too long. The limit is 200,000 characters.")
    text = text.lstrip("\ufeff")
    head = text.split("\n", 1)[0]
    mark = "\t" if "\t" in head else ";" if ";" in head and "," not in head else ","
    try:
        rows = [r for r in enumerate(csv.reader(io.StringIO(text), delimiter=mark, strict=True), 1) if any(c.strip() for c in r[1])]
    except csv.Error as error:
        raise TableError(f"The table cannot be read: {error}.") from error
    if not rows:
        raise TableError("The table is empty.")
    names = [c.strip().lower() for c in rows[0][1]]
    missing = [c for c in ("request", "option") if c not in names]
    if missing:
        raise TableError(f"The first row must name the columns. Missing: {', '.join(missing)}.")
    unknown = [c for c in names if c and c not in COLUMNS]
    if unknown:
        raise TableError(f"Unknown column “{unknown[0][:40]}”. Known are: {', '.join(COLUMNS)}.")

    made: dict[str, dict] = {}
    for line, cells in rows[1:]:
        if len(cells) > len(names):
            raise TableError(f"Row {line} has {len(cells)} cells, but there are {len(names)} columns. Put text with a comma in quotes.")
        row = dict.fromkeys(COLUMNS, "") | {n: c.strip() for n, c in zip(names, cells, strict=False)}
        title, kind = row["request"], row["option"].lower()
        if not title:
            raise TableError(f"Row {line} has no request.")
        if len(title) > 80:
            raise TableError(f"Row {line}: the name “{title[:40]}…” is longer than 80 characters.")
        if kind not in ("today", "build", "buy", "stop"):
            raise TableError(f"Row {line}: the option must be today, build, buy or stop, not “{row['option'][:40]}”.")
        health = row["health data"].lower()
        if health not in ("", "yes", "no"):
            raise TableError(f"Row {line}: “health data” must be yes or no.")
        item = made.setdefault(title, {"id": title, "title": title, "asked_by": row["asked by"] or "not named", "options": [],
                                       "due": None, "needs": "", "agreement": None, "line": line})
        # These belong to the request, so one filled row is enough.
        for field, column in (("due", "due month"), ("agreement", "agreement month")):
            item[field] = _whole(row, column, line) or item[field]
        item["needs"] = row["needs"] or item["needs"]
        run = {"upkeep": {s: _number(row, f"upkeep {s}", line) for s in SKILLS},
               "monthly": _number(row, "per month", line), "hours_back": _number(row, "hours back", line)}
        if kind == "today":
            item["today"] = run
        else:
            item["options"].append(run | {"kind": kind, "effort": {s: _number(row, s, line) for s in SKILLS},
                                          "months": _whole(row, "work months", line) or 1,
                                          "once": _number(row, "once", line), "health_data": health == "yes"})
    if not made:
        raise TableError("The table has a heading but no request.")
    out = []
    for title, item in made.items():
        line = item.pop("line")
        if not item["options"]:
            raise TableError(f"Row {line}: “{title[:60]}” has no option to build, buy or stop.")
        try:
            out.append(Item(**item))
        except ValidationError as error:
            first = error.errors()[0]
            where = " ".join(str(x) for x in first["loc"] if not isinstance(x, int)).replace("_", " ")
            raise TableError(f"“{title[:60]}”, {where}: {first['msg'].lower()}.") from error
    if len(out) > MAX_ITEMS:
        raise TableError(f"The table has {len(out)} requests. The limit is {MAX_ITEMS}.")
    try:
        check_references(out)
    except ValueError as error:
        raise TableError(f"{error}.") from error
    return out
