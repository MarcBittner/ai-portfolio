"""Reads the four CSV files. Every problem is reported with its file and row, not only the first."""
import csv
import io
from dataclasses import dataclass, field
from datetime import date, timedelta

COLUMNS = {
    "people": ["person_id", "site", "function", "licensed", "trained_on", "check_score"],
    "groups": ["site", "function", "data", "approved_tool", "access_at_work", "manager_expects", "champion",
               "workshop_booked"],
    "usage": ["week", "person_id", "days", "workflow", "runs", "blocked"],
    "workflows": ["workflow", "minutes_before", "minutes_with_ai", "check_minutes", "timed_samples"],
}
PERSONAL = {"name", "full_name", "first_name", "last_name", "email", "e-mail", "mail", "phone"}
MAX_ROWS = 60_000
MAX_GROUPS = 40
MAX_SHOWN = 12


class DataError(ValueError):
    def __init__(self, problems: list[str]):
        super().__init__("; ".join(problems))
        more = len(problems) - MAX_SHOWN
        self.problems = problems[:MAX_SHOWN] + ([f"and {more} more like these"] if more > 0 else [])


@dataclass
class Person:
    group: str
    licensed: bool
    attended: bool
    passed: bool


@dataclass
class Use:
    week: int  # 0 is the first week in the file
    days: int
    workflow: str
    runs: int
    blocked: int


@dataclass
class Workflow:
    name: str
    before: float
    with_ai: float
    check: float
    samples: int

    @property
    def saved(self) -> float:
        return self.before - self.with_ai - self.check

    @property
    def timed(self) -> bool:
        return self.samples >= 5


@dataclass
class Data:
    people: dict[str, Person]
    groups: dict[str, dict]
    usage: dict[str, list[Use]]
    workflows: dict[str, Workflow]
    weeks: int
    latest: date
    warnings: list[str] = field(default_factory=list)


def tidy(text: str) -> str:
    return " ".join(text.split())


def key(text: str) -> str:
    return tidy(text).casefold()


def group_id(site: str, function: str) -> str:
    return f"{key(site)}|{key(function)}"


def rows(name: str, text: str, problems: list[str]) -> list[tuple[int, dict[str, str]]]:
    text = text.lstrip("\ufeff").replace("\x00", "")
    if not text.strip():
        problems.append(f"{name}: the file is empty")
        return []
    first = next(line for line in text.splitlines() if line.strip())
    delimiter = max(",;\t", key=first.count)
    try:
        lines = enumerate(csv.reader(io.StringIO(text), delimiter=delimiter), start=1)
        table = [(n, cells) for n, cells in lines if any(c.strip() for c in cells)]
    except csv.Error as e:
        problems.append(f"{name}: not readable as CSV ({e})")
        return []
    header = [key(h).replace(" ", "_") for h in table[0][1]]
    personal = sorted(PERSONAL & set(header))
    if personal:
        problems.append(f"{name}: remove the column {', '.join(personal)}. Use staff numbers, not names or addresses")
    missing = [c for c in COLUMNS[name] if c not in header]
    if missing:
        problems.append(f"{name}: missing column {', '.join(missing)}")
    if personal or missing:
        return []
    if len(table) - 1 > MAX_ROWS:
        problems.append(f"{name}: {len(table) - 1} rows, the limit is {MAX_ROWS}")
        return []
    out = []
    for n, cells in table[1:]:
        if len(cells) != len(header):
            problems.append(f"{name} row {n}: {len(cells)} values for {len(header)} columns")
            continue
        out.append((n, {h: tidy(c) for h, c in zip(header, cells, strict=True)}))
    return out


class Reader:
    """Turns one cell into a value, and notes the file, row and column when it cannot."""

    def __init__(self, name: str, problems: list[str]):
        self.name, self.problems = name, problems

    def bad(self, n: int, column: str, value: str, wanted: str):
        self.problems.append(f"{self.name} row {n}: {column} is '{value[:40]}', expected {wanted}")

    def flag(self, n: int, row: dict, column: str) -> bool:
        v = row[column].casefold()
        if v not in ("yes", "no"):
            self.bad(n, column, row[column], "yes or no")
        return v == "yes"

    def number(self, n: int, row: dict, column: str, high: float, whole: bool = True) -> float:
        v = row[column]
        try:
            x = int(v) if whole else float(v)
        except ValueError:
            x = -1
        if not 0 <= x <= high:
            self.bad(n, column, v, f"{'a whole number' if whole else 'a number'} from 0 to {high:g}")
            return 0
        return x

    def day(self, n: int, row: dict, column: str) -> date | None:
        try:
            return date.fromisoformat(row[column])
        except ValueError:
            self.bad(n, column, row[column], "a date like 2026-12-14")
            return None


def load(files: dict[str, str]) -> Data:
    problems: list[str] = []
    warnings: list[str] = []
    table = {name: rows(name, files.get(name, ""), problems) for name in COLUMNS}
    if problems:
        raise DataError(problems)

    r = Reader("groups", problems)
    groups: dict[str, dict] = {}
    for n, row in table["groups"]:
        gid = group_id(row["site"], row["function"])
        if not row["site"] or not row["function"]:
            problems.append(f"groups row {n}: site and function are both needed")
        if gid in groups:
            problems.append(f"groups row {n}: {row['site']} {row['function']} is listed twice")
        if row["data"].casefold() not in ("open", "controlled"):
            r.bad(n, "data", row["data"], "open or controlled")
        groups[gid] = {"site": row["site"], "function": row["function"],
                       "controlled": row["data"].casefold() == "controlled",
                       **{c: r.flag(n, row, c) for c in COLUMNS["groups"][3:]}}
    if len(groups) > MAX_GROUPS:
        problems.append(f"groups: {len(groups)} groups, the limit is {MAX_GROUPS}")

    r = Reader("people", problems)
    people: dict[str, Person] = {}
    homeless: dict[str, list[int]] = {}
    for n, row in table["people"]:
        gid = group_id(row["site"], row["function"])
        if "@" in row["person_id"]:
            problems.append(f"people row {n}: person_id looks like an address. Use staff numbers")
        if not row["person_id"] or row["person_id"] in people:
            problems.append(f"people row {n}: person_id is {'listed twice' if row['person_id'] else 'empty'}")
        if gid not in groups:
            homeless.setdefault(f"{row['site']} {row['function']}", []).append(n)
        attended = bool(row["trained_on"]) and r.day(n, row, "trained_on") is not None
        score = r.number(n, row, "check_score", 100) if row["check_score"] else 0
        people[row["person_id"]] = Person(gid, r.flag(n, row, "licensed"), attended, score >= 70)
    for name, found in homeless.items():
        problems.append(f"people row {found[0]}: {name} is not in the groups file ({len(found)} rows in all)")

    r = Reader("workflows", problems)
    workflows: dict[str, Workflow] = {}
    for n, row in table["workflows"]:
        if not row["workflow"] or key(row["workflow"]) in workflows:
            problems.append(f"workflows row {n}: workflow is {'listed twice' if row['workflow'] else 'empty'}")
        minutes = [r.number(n, row, c, 10_000, whole=False) for c in COLUMNS["workflows"][1:4]]
        samples = int(r.number(n, row, "timed_samples", 100_000))
        workflows[key(row["workflow"])] = Workflow(row["workflow"], *minutes, samples)

    r = Reader("usage", problems)
    raw, strangers, untracked = [], set(), set()
    for n, row in table["usage"]:
        day = r.day(n, row, "week")
        days, runs, blocked = (int(r.number(n, row, c, h)) for c, h in (("days", 7), ("runs", 1000), ("blocked", 1000)))
        if day is None:
            continue
        workflow = key(row["workflow"])
        if workflow and workflow not in workflows:
            untracked.add(row["workflow"])
            workflow = ""
        if row["person_id"] not in people:
            strangers.add(row["person_id"])
            continue
        raw.append((row["person_id"], day - timedelta(days=day.weekday()), days, workflow, runs, blocked))
    if problems:
        raise DataError(problems)
    if not raw:
        raise DataError(["usage: no row belongs to anyone in the people file"])

    first, latest = min(x[1] for x in raw), max(x[1] for x in raw)
    weeks = (latest - first).days // 7 + 1
    if weeks < 4:
        raise DataError([f"usage: covers {weeks} week(s). A habit needs at least four weeks to show"])
    if weeks > 104:
        raise DataError([f"usage: covers {weeks} weeks, the limit is 104. Check the dates"])
    usage: dict[str, list[Use]] = {}
    for pid, week, *rest in raw:
        usage.setdefault(pid, []).append(Use((week - first).days // 7, *rest))

    if strangers:
        warnings.append(f"Usage of {len(strangers)} people who are not in the people file was left out.")
    if untracked:
        warnings.append(f"Not in the workflows file, so counted as general use: {', '.join(sorted(untracked)[:5])}.")
    staffed = {p.group for p in people.values()}
    empty = [f"{g['site']} {g['function']}" for gid, g in groups.items() if gid not in staffed]
    if empty:
        warnings.append(f"No people listed for {', '.join(empty[:5])}.")
    if weeks < 8:
        warnings.append(f"Usage covers {weeks} weeks. Eight are needed to tell stalled from growing.")
    return Data(people, {g: v for g, v in groups.items() if g in staffed}, usage, workflows, weeks, latest, warnings)
