"""The source tables: one row per cell, with the words a report uses for each result."""

import csv
import io
import re
from dataclasses import dataclass, field
from decimal import Decimal

COLUMNS = ["table", "population", "measure", "words", "visit", "arm", "stat", "value", "must"]
STATS = {
    "n": "number of patients", "N": "number of patients in the group", "pct": "percent", "mean": "mean", "se": "standard error", "sd": "standard deviation",
    "diff": "difference from control", "ci_low": "lower confidence limit", "ci_high": "upper confidence limit", "p": "p-value",
}
MAX_ROWS = 400


class TableError(ValueError):
    def __init__(self, faults: list[str]):
        super().__init__(" ".join(faults))
        self.faults = faults


@dataclass(frozen=True)
class Cell:
    table: str
    population: str
    measure: str
    visit: str
    arm: str
    stat: str
    shown: str
    must: bool

    @property
    def id(self) -> str:
        return f"{self.table}|{self.measure}|{self.visit}|{self.arm}|{self.stat}"

    @property
    def below(self) -> bool:
        return self.shown.startswith("<")

    @property
    def value(self) -> Decimal:
        return Decimal(self.shown.lstrip("<"))


@dataclass
class Tables:
    cells: list[Cell]
    words: dict[str, list[str]]  # measure -> what a report calls it
    arms: list[str]
    names: dict[str, list[str]] = field(default_factory=dict)  # arm -> what a report calls it

    def of(self, measure: str, arm: str | None = None, stat: str | None = None) -> list[Cell]:
        return [c for c in self.cells if c.measure == measure and (arm is None or c.arm == arm) and (stat is None or c.stat == stat)]

    def one(self, measure: str, arm: str, stat: str, visit: str | None = None) -> Cell | None:
        return next((c for c in self.of(measure, arm, stat) if visit is None or c.visit == visit), None)

    @property
    def measures(self) -> list[str]:
        return list(self.words)

    @property
    def control(self) -> str | None:
        """The arm the others are compared with: the one that has no difference or p-value of its own."""
        compared = {c.arm for c in self.cells if c.stat in ("diff", "p")}
        left = [a for a in self.arms if a not in compared]
        return left[0] if compared and len(left) == 1 else next((a for a in self.arms if a.lower() == "placebo"), None)


def short_names(arms: list[str]) -> dict[str, list[str]]:
    """'Study drug 50 mg' is also '50 mg' when another arm shares its first words."""
    out = {a: [a.lower()] for a in arms}
    for a in arms:
        words = a.lower().split()
        for b in arms:
            other = b.lower().split()
            shared = 0
            while a != b and shared < min(len(words), len(other)) - 1 and words[shared] == other[shared]:
                shared += 1
            rest = " ".join(words[shared:])
            if shared and len(rest) > 2 and re.search(r"[a-z]", rest):  # not the 'a' of 'Arm A' or the '1' of 'Cohort 1'
                out[a].append(rest)
        out[a] = sorted(set(out[a]), key=len, reverse=True)
    return out


def parse(text: str) -> Tables:
    text = text.lstrip("\ufeff").strip()
    if not text:
        raise TableError(["The tables are empty."])
    first = text.splitlines()[0]
    try:
        rows = list(csv.reader(io.StringIO(text), delimiter="\t" if "\t" in first else ","))
    except csv.Error as e:
        raise TableError(["The tables are not in rows and columns."]) from e
    head = [h.strip() if h.strip() == "N" else h.strip().lower() for h in rows[0]]
    missing = [c for c in COLUMNS if c not in head and c not in ("must", "visit")]
    if missing:
        raise TableError([f"The first line must name the columns. Missing: {', '.join(missing)}."])
    if len(rows) - 1 > MAX_ROWS:
        raise TableError([f"{len(rows) - 1} rows. The limit is {MAX_ROWS}."])
    faults, cells, words, arms, seen = [], [], {}, [], {}
    for line, row in enumerate(rows[1:], 2):
        if not any(c.strip() for c in row):
            continue
        got = {c: (row[head.index(c)].strip() if c in head and head.index(c) < len(row) else "") for c in COLUMNS}
        stat = got["stat"] if got["stat"] == "N" else got["stat"].lower()
        blank = [c for c in ("table", "population", "measure", "arm") if not got[c]]
        if blank:
            faults.append(f"Line {line}: {', '.join(blank)} is empty.")
            continue
        if stat not in STATS:
            faults.append(f'Line {line}: stat is "{got["stat"][:20]}". Use {", ".join(STATS)}.')
            continue
        shown = got["value"].replace("−", "-").replace("–", "-").replace(" ", "")
        if not re.fullmatch(r"(?:<\d*\.?\d+)" if stat == "p" and shown.startswith("<") else r"-?\d{1,9}(?:\.\d{1,6})?|\.\d{1,6}", shown) or len(shown) > 17:
            faults.append(f'Line {line}: value is "{got["value"][:20]}", not a number.')
            continue
        for c in ("table", "measure", "visit", "arm"):
            got[c] = got[c].replace("|", "/")  # the bar joins the parts of a cell's name
        cell = Cell(got["table"][:40], got["population"][:80], got["measure"][:80], got["visit"][:40], got["arm"][:60], stat, shown,
                    got["must"].lower() in ("yes", "y", "1", "true"))
        if cell.id in seen:
            faults.append(f"Line {line}: the same cell is already on line {seen[cell.id]}.")
            continue
        seen[cell.id] = line
        cells.append(cell)
        if cell.arm not in arms:
            arms.append(cell.arm)
        terms = words.setdefault(cell.measure, [])
        for t in [*got["words"].lower().split("|"), cell.measure.lower()]:
            t = re.sub(r"\s+", " ", t.strip())[:80]
            if t and t not in terms:
                terms.append(t)
    if faults:
        raise TableError(faults[:12])
    if not cells:
        raise TableError(["There is a heading and no rows."])
    if len(arms) > 8 or len(words) > 60:
        raise TableError([f"{len(arms)} groups and {len(words)} results. The limit is 8 groups and 60 results."])
    return Tables(cells, words, arms, short_names(arms))
