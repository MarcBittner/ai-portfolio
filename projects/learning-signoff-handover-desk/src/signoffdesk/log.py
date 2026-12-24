"""The review log as CSV: the one file a practice lead has to keep."""
import csv
import io
import re
from datetime import timedelta

from pydantic import ValidationError

from .criteria import STAGE_NAMES
from .models import Row

COLUMNS = list(Row.model_fields)
REQUIRED = ["work_id", "date", "group", "stage", "lead_flags", "second_flags"]
MAX_ROWS = 2000
MAX_GROUPS = 40
STAGE_WORDS = {name.lower(): key for key, name in STAGE_NAMES.items()}


class BadLog(Exception):
    def __init__(self, problems: list[str]):
        super().__init__("; ".join(problems))
        self.problems = problems


def flags(cell: str) -> list[str] | None:
    words = [w.strip().lower() for w in re.split(r"[;|]", cell) if w.strip()]
    if not words:
        return None
    return [] if words == ["none"] else words


def problem(e: ValidationError) -> str:
    first = e.errors()[0]
    where = first["loc"][0] if first["loc"] else "row"
    if where == "date":
        return "date: write it as YYYY-MM-DD"
    return f"{where}: {first['msg'].removeprefix('Value error, ')}"


def check_whole(rows: list[Row]) -> None:
    """Rules about the log as a whole, for imports and for rows sent by the page alike."""
    problems = []
    if len(rows) > MAX_ROWS:
        problems.append(f"The log has {len(rows)} rows. The limit is {MAX_ROWS}.")
    if len({r.group for r in rows}) > MAX_GROUPS:
        problems.append(f"The log has more than {MAX_GROUPS} groups.")
    if len({r.work_id for r in rows}) != len(rows):
        problems.append("Two rows have the same work_id.")
    if rows:
        dates = sorted(r.date for r in rows)
        # The window counts back from the latest date, so one mistyped year would silently empty the board.
        if len(dates) > 1 and dates[-1] - dates[-2] > timedelta(days=120):
            problems.append(f"The latest date, {dates[-1]}, is far after all others. Is it a typing mistake?")
    if problems:
        raise BadLog(problems)


def parse(text: str) -> list[Row]:
    reader = csv.reader(io.StringIO(text.lstrip("\ufeff").strip()))
    try:
        head = [h.strip().lower() for h in next(reader, [])]
        lines = [(reader.line_num, r) for r in reader]
    except csv.Error as e:
        raise BadLog([f"This is not a readable CSV file: {e}."]) from e
    lacks = [c for c in REQUIRED if c not in head]
    if lacks:
        raise BadLog([f"Line 1: missing column {', '.join(lacks)}. The first line must name the columns."])
    rows, problems, seen = [], [], {}
    for line, values in lines:
        if not any(v.strip() for v in values):
            continue
        cells = {k: v.strip() for k, v in zip(head, values, strict=False) if k in COLUMNS}
        data = {k: v for k, v in cells.items() if v != "" and not k.endswith("_flags")}
        data |= {k: flags(cells.get(k, "")) for k in ("lead_flags", "second_flags")}
        stage = data.get("stage", "").lower()
        data["stage"] = STAGE_WORDS.get(stage, stage)
        data["status"] = data.get("status", "done").lower()
        try:
            row = Row.model_validate(data)
        except ValidationError as e:
            problems.append(f"Line {line}: {problem(e)}")
            continue
        if row.work_id in seen:
            problems.append(f"Line {line}: {row.work_id} is already on line {seen[row.work_id]}")
        seen[row.work_id] = line
        rows.append(row)
    if problems:
        extra = [f"and {len(problems) - 8} more"] if len(problems) > 8 else []
        raise BadLog(problems[:8] + extra)
    if not rows:
        raise BadLog(["The log has a header but no rows."])
    check_whole(rows)
    return rows


def dump(rows: list[Row]) -> str:
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(COLUMNS)
    for r in rows:
        d = r.model_dump(mode="json")
        w.writerow([("" if v is None else "none" if v == [] else ";".join(v) if isinstance(v, list) else
                     f"{v:g}" if isinstance(v, float) else v) for v in (d[c] for c in COLUMNS)])
    return out.getvalue()
