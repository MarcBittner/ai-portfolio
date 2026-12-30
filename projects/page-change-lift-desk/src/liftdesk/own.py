"""A visitor's own table: page, week, clicks, changed."""
from __future__ import annotations

import csv
import io

MAX_PAGES = 600
MAX_WEEKS = 260


def parse(text: str) -> tuple[dict[str, list], list[str], list[str]]:
    """Raises ValueError naming the line and column that is wrong."""
    reader = csv.DictReader(io.StringIO(text.strip().lstrip("\ufeff")))
    need = ["page", "week", "clicks", "changed"]
    if not reader.fieldnames or any(n not in reader.fieldnames for n in need):
        raise ValueError("csv: the first line must be page,week,clicks,changed")
    cells: dict[tuple[str, int], int] = {}
    flag: dict[str, str] = {}
    for line, row in enumerate(reader, start=2):
        page = (row["page"] or "").strip()
        if not page:
            raise ValueError(f"csv line {line}: page is empty")
        for column, top in (("week", MAX_WEEKS), ("clicks", 10**9)):
            value = (row[column] or "").strip()
            if not (value.isascii() and value.isdigit() and len(value) <= 10 and int(value) <= top):
                raise ValueError(f"csv line {line}: {column} must be a whole number from 0 to {top}")
        changed = (row["changed"] or "").strip()
        if changed not in ("0", "1"):
            raise ValueError(f"csv line {line}: changed must be 0 or 1")
        if flag.setdefault(page, changed) != changed:
            raise ValueError(f"csv line {line}: changed differs from an earlier line of {page}")
        key = (page, int(row["week"]))
        if key in cells:
            raise ValueError(f"csv line {line}: week {key[1]} of {page} appears twice")
        cells[key] = int(row["clicks"])
        if len(flag) > MAX_PAGES:
            raise ValueError(f"csv: more than {MAX_PAGES} pages")
    if not cells:
        raise ValueError("csv: no data lines")
    first, last = min(w for _, w in cells), max(w for _, w in cells)
    series = {p: [cells.get((p, w)) for w in range(first, last + 1)] for p in flag}
    return series, [p for p, c in flag.items() if c == "1"], [p for p, c in flag.items() if c == "0"]


def first_week(text: str) -> int:
    return min(int(r["week"]) for r in csv.DictReader(io.StringIO(text.strip().lstrip("\ufeff"))))
