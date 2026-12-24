"""Reads a case log: one row per case, with or without AI. Bad rows are named, never guessed at."""
import csv
import io
import math
import re
from typing import NamedTuple

MAX_ROWS, MAX_PILOTS, MAX_BAD_SHARE = 20_000, 12, 0.10
REQUIRED = ["pilot", "case_id", "case_type", "member_group", "reviewer", "arm", "minutes"]
OPTIONAL = ["rework_minutes", "second_read"]
ARMS = {"ai": "ai", "with ai": "ai", "usual": "usual", "without ai": "usual", "no ai": "usual"}
READS = {"": None, "right": "right", "correct": "right", "wrong": "wrong", "incorrect": "wrong"}
PERSONAL = re.compile(r"^(member_?id|patient.*|.*birth.*|dob|ssn|mrn|.*social_security.*|first_?name|last_?name|"
                      r"member_?name|address|phone|email|medicaid_?id|medicare_?id|zip.*)$")


class Case(NamedTuple):
    pilot: str
    case_id: str
    kind: str
    group: str
    reviewer: str
    arm: str
    minutes: float
    rework: float
    read: str | None


class BadLog(ValueError):
    pass


def _minutes(text: str, column: str) -> float:
    try:
        value = float(text)
    except ValueError:
        raise ValueError(f"{column} is not a number: {text[:20]!r}") from None
    if not math.isfinite(value) or value < 0 or value > 10_000:
        raise ValueError(f"{column} must be between 0 and 10,000")
    return value


def _case(row: dict[str, str]) -> Case:
    for column in REQUIRED:
        if not row[column]:
            raise ValueError(f"{column} is empty")
        if len(row[column]) > 80:
            raise ValueError(f"{column} is longer than 80 characters")
    arm = ARMS.get(row["arm"].lower())
    if not arm:
        raise ValueError(f"arm must be ai or usual, not {row['arm'][:20]!r}")
    read = row.get("second_read", "").lower()
    if read not in READS:
        raise ValueError(f"second_read must be right, wrong or empty, not {read[:20]!r}")
    minutes = _minutes(row["minutes"], "minutes")
    if minutes == 0:
        raise ValueError("minutes is 0")
    return Case(row["pilot"], row["case_id"], row["case_type"], row["member_group"], row["reviewer"], arm, minutes,
                _minutes(row.get("rework_minutes") or "0", "rework_minutes"), READS[read])


def parse(text: str) -> tuple[list[Case], list[str]]:
    text = text.lstrip("\ufeff").strip()
    if not text:
        raise BadLog("The log is empty.")
    first = text.splitlines()[0]
    lines = csv.reader(io.StringIO(text), delimiter="\t" if "\t" in first else ";" if ";" in first else ",")
    try:
        head = [re.sub(r"[^a-z0-9]+", "_", h.strip().lower()).strip("_") for h in next(lines)]
        if personal := [h for h in head if PERSONAL.match(h)]:
            raise BadLog(f"Remove the column {', '.join(personal)} first. This desk needs no member details.")
        if missing := [c for c in REQUIRED if c not in head]:
            raise BadLog(f"The first line must name the columns. Missing: {', '.join(missing)}.")
        if twice := sorted({c for c in REQUIRED + OPTIONAL if head.count(c) > 1}):
            raise BadLog(f"The column {', '.join(twice)} is there twice.")
        good, bad, seen, total = [], [], set(), 0
        for cells in lines:
            if not any(c.strip() for c in cells):
                continue
            total += 1
            if total > MAX_ROWS:
                raise BadLog(f"The log has more than {MAX_ROWS:,} rows.")
            try:
                if len(cells) != len(head):
                    raise ValueError(f"has {len(cells)} cells, the first line has {len(head)}")
                case = _case(dict(zip(head, (c.strip() for c in cells), strict=True)))
                if (case.pilot, case.case_id) in seen:
                    raise ValueError(f"case {case.case_id} is in this pilot twice")
                seen.add((case.pilot, case.case_id))
                good.append(case)
            except ValueError as e:
                bad.append(f"Line {lines.line_num}: {e}.")
    except csv.Error as e:
        raise BadLog(f"Line {lines.line_num}: the file cannot be read as a table ({e}).") from e
    if not total:
        raise BadLog("The log has a first line but no cases.")
    if len(bad) > total * MAX_BAD_SHARE:
        raise BadLog(f"{len(bad)} of {total} rows cannot be used, too many to trust the rest. {' '.join(bad[:5])}")
    if len({c.pilot for c in good}) > MAX_PILOTS:
        raise BadLog(f"The log holds more than {MAX_PILOTS} pilots.")
    return good, bad
