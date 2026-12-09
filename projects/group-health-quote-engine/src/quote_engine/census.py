"""Census text to people. A row that cannot be read exactly becomes an issue, never a guess."""
from __future__ import annotations

import csv
import io
from dataclasses import dataclass, field

from . import rules

HEADER = ["employee", "status", "age", "zip", "spouse_age", "child_ages"]
MAX_ROWS = 200


@dataclass
class Employee:
    id: str
    status: str
    age: int
    zip: str
    spouse_age: int | None = None
    child_ages: list[int] = field(default_factory=list)


def _age(text: str, low: int, high: int, what: str) -> int:
    if not text:
        raise ValueError(f"{what} is missing")
    if not (text.isascii() and text.isdigit() and len(text) <= 3 and low <= int(text) <= high):
        raise ValueError(f"{what} '{text[:12]}' is not a whole number from {low} to {high}")
    return int(text)


def parse(text: str) -> tuple[list[Employee], list[dict]]:
    rows = [[c.strip() for c in r] for r in csv.reader(io.StringIO(text.strip())) if any(c.strip() for c in r)]
    if not rows or [c.lower() for c in rows[0]] != HEADER:
        return [], [{"row": 1, "who": "header", "problem": "first line must be: " + ",".join(HEADER)}]
    people: list[Employee] = []
    issues: list[dict] = []
    seen: set[str] = set()
    if len(rows) - 1 > MAX_ROWS:
        issues.append({"row": MAX_ROWS + 2, "who": "census", "problem": f"more than {MAX_ROWS} rows"})
    for n, raw in enumerate(rows[1 : MAX_ROWS + 1], start=2):
        who = (raw[0][:24] if raw else "") or f"row {n}"
        try:
            if len(raw) != len(HEADER):
                raise ValueError(f"expected {len(HEADER)} columns, found {len(raw)}")
            ident, status, age, zip_code, spouse, children = raw
            status = status.lower()
            if not ident:
                raise ValueError("employee id is missing")
            if ident in seen:
                raise ValueError("employee id appears twice")
            seen.add(ident)
            if status not in ("enrolled", "waived"):
                raise ValueError("status must be enrolled or waived")
            if status == "waived":
                people.append(Employee(ident, status, 0, zip_code))
                continue
            if len(zip_code) != 5 or not zip_code.isdigit():
                raise ValueError(f"ZIP '{zip_code[:12]}' is not five digits")
            if zip_code[:3] not in rules.AREAS:
                raise ValueError(f"ZIP {zip_code} is outside the rated areas")
            kids = [_age(c.strip(), 0, 99, "child age") for c in children.split(";") if c.strip()]
            too_old = [k for k in kids if k >= rules.CHILD_AGE_LIMIT]
            if too_old:
                raise ValueError(f"dependent aged {too_old[0]} cannot be covered as a child (limit is under {rules.CHILD_AGE_LIMIT})")
            people.append(Employee(ident, status, _age(age, 16, 99, "age"), zip_code,
                                   _age(spouse, 16, 99, "spouse age") if spouse else None, kids))
        except ValueError as e:
            issues.append({"row": n, "who": who, "problem": str(e)})
    return people, issues
