"""Reads and writes the two lists a team already keeps in a sheet."""
import csv
import io
import re
from datetime import date

from .model import Plan

ENV_COLUMNS = ["name", "weeks", "started", "devops", "cloud", "systems", "us_only", "after", "bake_weeks",
               "aws_monthly", "freezes", "freeze_credit"]
FINISHED_COLUMNS = ["name", "planned", "actual"]
ENV_HEADER = ",".join(ENV_COLUMNS)
YES_NO = {"yes": True, "no": False}


class ImportProblem(ValueError):
    def __init__(self, errors: list[str]):
        super().__init__(errors[0])
        self.errors = errors


def _number(text: str) -> float:
    text = text.replace("$", "").replace(" ", "")
    if re.fullmatch(r"\d{1,3}(,\d{3})+(\.\d+)?", text):
        text = text.replace(",", "")
    return float(text) if text else 0.0


def _whole(text: str) -> int:
    value = _number(text)
    if value != int(value):
        raise ValueError(text)
    return int(value)


def _yes_no(text: str) -> bool:
    return YES_NO[text.lower() or "no"]


def _freezes(text: str) -> list[dict]:
    out = []
    for part in filter(None, (p.strip() for p in text.split(";"))):
        start, end = part.split("/")
        out.append({"start": date.fromisoformat(start.strip()), "end": date.fromisoformat(end.strip())})
    return out


READERS = {
    "name": (str, "a name"), "after": (str, "a name"),
    "weeks": (_number, "a number"), "planned": (_number, "a number"), "actual": (_number, "a number"),
    "aws_monthly": (_number, "a number"), "freeze_credit": (_number, "a number"),
    "devops": (_whole, "a whole number"), "cloud": (_whole, "a whole number"), "systems": (_whole, "a whole number"),
    "bake_weeks": (_whole, "a whole number"), "started": (_yes_no, "yes or no"), "us_only": (_yes_no, "yes or no"),
    "freezes": (_freezes, "dates like 2027-05-15/2027-09-10, with ; between two freezes"),
}


def _read(label: str, text: str, columns: list[str]) -> list[dict]:
    text = text.lstrip("\ufeff")
    delimiter = "\t" if "\t" in text.split("\n", 1)[0] else ","
    try:
        lines = list(csv.reader(io.StringIO(text), delimiter=delimiter))
    except csv.Error:
        raise ImportProblem([f"{label}: this is not a list with commas or tabs. Look for a stray quote mark."]) from None
    header = [c.strip().lower() for c in lines[0]] if lines else []
    if header != columns:
        raise ImportProblem([f"{label}, line 1: the columns must be {','.join(columns)}"])
    rows, errors = [], []
    for number, cells in enumerate(lines[1:], start=2):
        if not any(c.strip() for c in cells):
            continue
        if len(cells) != len(columns):
            errors.append(f"{label}, line {number}: {len(cells)} columns, expected {len(columns)}")
            continue
        row = {}
        for column, cell in zip(columns, cells, strict=True):
            read, expected = READERS[column]
            try:
                row[column] = read(cell.strip())
            except (ValueError, KeyError, OverflowError):
                errors.append(f"{label}, line {number}, {column}: '{cell.strip()[:40]}' is not {expected}")
        rows.append(row)
    if errors:
        raise ImportProblem(errors[:20])
    if not rows:
        raise ImportProblem([f"{label}: there are no rows under the column names"])
    return rows


def read_environments(text: str) -> list[dict]:
    return _read("Clients to move", text, ENV_COLUMNS)


def read_finished(text: str) -> list[dict]:
    return _read("Finished moves", text, FINISHED_COLUMNS)


def _cell(value) -> str:
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, list):
        return ";".join(f"{f.start}/{f.end}" for f in value)
    return f"{value:.12g}" if isinstance(value, float) else str(value)


def _write(rows: list, columns: list[str]) -> str:
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(columns)
    writer.writerows([_cell(getattr(r, c)) for c in columns] for r in rows)
    return out.getvalue()


def environments_csv(plan: Plan) -> str:
    return _write(plan.environments, ENV_COLUMNS)


def finished_csv(plan: Plan) -> str:
    return _write(plan.finished, FINISHED_COLUMNS)
