"""Reads the three files a client can export from an old warehouse: its tables, its SQL and its query log."""
import csv
import io
import re
from dataclasses import dataclass, field

from .sql import Scan, scan

HEADER = re.compile(r"^\s*--\s*(?:(job)\s*:\s*(.*?)|(view)\b.*)\s*$", re.I)
MONTH = re.compile(r"20\d\d-(0[1-9]|1[0-2])")
MOST = {"tables": 2000, "jobs": 1000, "log": 10000}
ELSEWHERE = "Not in the table list"


class FileError(Exception):
    def __init__(self, problems: list[str]):
        super().__init__(problems[0])
        self.problems = problems[:12]


@dataclass(frozen=True)
class Table:
    name: str
    size_gb: float
    area: str


@dataclass(frozen=True)
class Job:
    name: str
    schedule: str
    text: str
    sql: Scan
    view: str = ""


@dataclass(frozen=True)
class Entry:
    month: str
    who: str
    kind: str
    runs: int
    text: str
    sql: Scan


@dataclass
class Estate:
    tables: dict[str, Table]
    jobs: dict[str, Job]
    log: list[Entry]
    unlisted: list[str] = field(default_factory=list)

    @property
    def months(self) -> list[str]:
        return sorted({e.month for e in self.log})


def _rows(text: str, label: str, columns: str, most: int, bad: list[str]):
    names = columns.split(",")
    reader = csv.reader(io.StringIO(text.lstrip("\ufeff"), newline=""))
    try:
        head = [c.strip().lower() for c in next(reader, [])]
        if head != names:
            bad.append(f"{label}: the first line must be {columns}")
            return
        for n, row in enumerate(reader):
            if n >= most:
                bad.append(f"{label}: more than {most} lines")
                return
            if not any(c.strip() for c in row):
                continue
            if len(row) != len(names):
                hint = ". Put a statement that holds a comma in double quotes" if label == "Log" and len(row) > len(names) else ""
                bad.append(f"{label}, line {reader.line_num}: {len(row)} columns instead of {len(names)}{hint}")
                continue
            yield reader.line_num, [c.strip() for c in row]
    except csv.Error as e:
        bad.append(f"{label}, line {reader.line_num}: {e}")


def _tables(text: str, bad: list[str]) -> dict[str, Table]:
    out: dict[str, Table] = {}
    for line, (name, size, area) in _rows(text, "Tables", "table,size_gb,area", MOST["tables"], bad):
        parts = re.sub(r'[\[\]"]', "", name).lower().split(".")
        key = ".".join(["dbo", *parts][-2:])
        if not all(parts):
            bad.append(f"Tables, line {line}: the table has no name")
        elif not re.fullmatch(r"\d{1,9}(\.\d+)?", size):
            bad.append(f"Tables, line {line}: size_gb must be a number")
        elif key in out:
            bad.append(f"Tables, line {line}: {key} is listed twice")
        else:
            out[key] = Table(key, float(size), area or "Other")
    if not out and not bad:
        bad.append("Tables: no table in the file")
    return out


def _jobs(text: str, bad: list[str]) -> dict[str, Job]:
    out: dict[str, Job] = {}
    parts: list[tuple[int, str, str, bool, list[str]]] = []
    for n, line in enumerate(text.lstrip("\ufeff").splitlines(), 1):
        m = HEADER.match(line)
        if m:
            name, _, schedule = (m[2] or "").partition("|")
            parts.append((n, name.strip(), schedule.strip(), bool(m[3]), []))
        elif parts:
            parts[-1][4].append(line)
    if not parts:
        bad.append("Jobs: no line that starts with -- job: or -- view")
    if len(parts) > MOST["jobs"]:
        bad.append(f"Jobs: more than {MOST['jobs']} jobs and views")
        return out
    for n, name, schedule, is_view, lines in parts:
        body = "\n".join(lines).strip()
        found = scan(body)
        view = ""
        if is_view:
            if len(found.writes) != 1:
                bad.append(f"Jobs, line {n}: no CREATE VIEW below -- view")
                continue
            view = name = next(iter(found.writes))
        if not name:
            bad.append(f"Jobs, line {n}: the job has no name")
        elif name.lower() in {k.lower() for k in out}:
            bad.append(f"Jobs, line {n}: {name} is there twice")
        elif not body:
            bad.append(f"Jobs, line {n}: {name} has no SQL below it")
        else:
            out[name] = Job(name, schedule, body, found, view)
    return out


def _log(text: str, bad: list[str]) -> list[Entry]:
    out, seen = [], {}
    for line, (month, who, kind, runs, statement) in _rows(text, "Log", "month,who,kind,runs,statement", MOST["log"], bad):
        if not MONTH.fullmatch(month):
            bad.append(f"Log, line {line}: month must look like 2026-03")
        elif kind not in ("reader", "system"):
            bad.append(f"Log, line {line}: kind must be reader or system")
        elif not re.fullmatch(r"\d{1,9}", runs) or int(runs) == 0:
            bad.append(f"Log, line {line}: runs must be a whole number above zero")
        elif not who or not statement:
            bad.append(f"Log, line {line}: who and statement must not be empty")
        else:
            if statement not in seen:
                seen[statement] = scan(statement)
            out.append(Entry(month, who, kind, int(runs), statement, seen[statement]))
    if not bad and not any(e.kind == "reader" for e in out):
        bad.append("Log: no reader has run anything")
    return out


def load(catalog: str, jobs: str, log: str) -> Estate:
    bad: list[str] = []
    estate = Estate(_tables(catalog, bad), _jobs(jobs, bad), _log(log, bad))
    if bad:
        raise FileError(bad)
    views = {j.view for j in estate.jobs.values() if j.view}
    for v in views & set(estate.tables):
        del estate.tables[v]
    # A table that SQL names but the list leaves out still has to be planned for, so it joins with no size.
    named = set()
    for s in [j.sql for j in estate.jobs.values()] + [e.sql for e in estate.log if e.kind == "reader"]:
        named |= s.reads | s.writes
    estate.unlisted = sorted(named - views - set(estate.tables))
    for name in estate.unlisted:
        estate.tables[name] = Table(name, 0.0, ELSEWHERE)
    return estate
