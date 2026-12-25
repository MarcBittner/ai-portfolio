"""Change records as CSV: one line per merged change, with where it waited and which defect it carried."""
import csv
import io
import math
from dataclasses import dataclass

CAUSES = {
    "contract": "Two services disagree", "money": "Wrong amount, tax or currency", "screen": "A screen or a flow is broken",
    "access": "Wrong permission", "speed": "Too slow or timed out",
}
COLUMNS = ("change", "area", "author", "risk", "review_hours", "ci_hours", "reruns", "affected_share", "manual_test_hours",
           "release_wait_hours", "defect", "found_by", "repair_hours", "cause", "note")
CHOICES = {"author": ("ai", "person"), "risk": ("low", "high"), "defect": ("none", "minor", "major"),
           "found_by": ("review", "manual", "customer")}
MAX_ROWS, MAX_AREAS, MAX_BYTES = 3000, 8, 1_000_000


class RecordError(ValueError):
    pass


@dataclass(frozen=True)
class Change:
    id: str
    area: str
    author: str
    risk: str
    review: float
    ci: float
    reruns: int
    affected: float
    manual: float
    wait: float
    defect: str
    found_by: str
    repair: float
    cause: str
    note: str
    line: int


def number(row: dict, name: str, most: float, whole: bool = False, blank: bool = False) -> float:
    raw = row[name]
    if blank and not raw:
        return 0
    try:
        v = float(raw)
    except ValueError:
        v = math.nan
    if not 0 <= v <= most or (whole and v != int(v)):
        raise RecordError(f"{name} is \"{raw[:30]}\". Use a {'whole ' if whole else ''}number from 0 to {most:g}")
    return int(v) if whole else v


def choice(row: dict, name: str) -> str:
    v = row[name].lower()
    if v not in CHOICES[name]:
        raise RecordError(f"{name} is \"{row[name][:30]}\". Use {', '.join(CHOICES[name])}")
    return v


def read_row(row: dict, line: int) -> Change:
    for name in ("change", "area"):
        if not 0 < len(row[name]) <= 40:
            raise RecordError(f"{name} must have 1 to 40 characters")
    defect = choice(row, "defect")
    cause = row["cause"].lower()
    if cause and cause not in CAUSES:
        raise RecordError(f"cause is \"{cause[:30]}\". Use {', '.join(CAUSES)} or leave it empty")
    if len(row["note"]) > 500:
        raise RecordError("note has more than 500 characters")
    return Change(row["change"], row["area"], choice(row, "author"), choice(row, "risk"), number(row, "review_hours", 2000),
                  number(row, "ci_hours", 200), number(row, "reruns", 50, whole=True), number(row, "affected_share", 1),
                  number(row, "manual_test_hours", 2000), number(row, "release_wait_hours", 5000), defect,
                  choice(row, "found_by") if defect != "none" else "", number(row, "repair_hours", 5000, blank=True),
                  cause if defect != "none" else "", row["note"], line)


def read_changes(text: str) -> list[Change]:
    if len(text.encode()) > MAX_BYTES:
        raise RecordError("The file is larger than 1 MB")
    reader = csv.reader(io.StringIO(text.lstrip("\ufeff"), newline=""), strict=True)
    out, seen, head = [], set(), None
    try:
        for cells in reader:
            line = reader.line_num
            cells = [c.strip() for c in cells]
            if not any(cells):
                continue
            if head is None:
                head = [c.lower() for c in cells]
                if missing := [c for c in COLUMNS if c not in head]:
                    raise RecordError(f"Missing column{'s' if len(missing) > 1 else ''} in line {line}: {', '.join(missing)}")
                continue
            try:
                if len(cells) != len(head):
                    raise RecordError(f"{len(cells)} values, but line 1 names {len(head)} columns")
                c = read_row(dict(zip(head, cells, strict=True)), line)
                if c.id in seen:
                    raise RecordError(f"change {c.id} is already in the file")
            except RecordError as e:
                raise RecordError(f"Line {line}: {e}") from None
            seen.add(c.id)
            out.append(c)
            if len(out) > MAX_ROWS:
                raise RecordError(f"More than {MAX_ROWS} changes. Export a shorter period")
    except csv.Error as e:
        raise RecordError(f"Line {reader.line_num}: {e}") from None
    if not out:
        raise RecordError("The file has no changes")
    if len({c.area for c in out}) > MAX_AREAS:
        raise RecordError(f"More than {MAX_AREAS} areas")
    return out


def by_area(changes: list[Change]) -> dict[str, list[Change]]:
    out: dict[str, list[Change]] = {}
    for c in changes:
        out.setdefault(c.area, []).append(c)
    return out
