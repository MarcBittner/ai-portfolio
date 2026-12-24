"""Five CSV exports in, one checked dataset out. Every problem is named by file and line."""
import csv
import io
import re
from dataclasses import dataclass
from datetime import date

HEADERS = {
    "tickets": ["ticket", "asset", "vuln", "title", "severity", "source_severity", "check", "opened", "status",
                "closed", "reason", "kev_listed"],
    "scans": ["date", "asset", "login", "found"],
    "assets": ["asset", "team", "pci", "retired"],
    "exceptions": ["ticket", "approver", "approved", "expires", "control"],
    "retests": ["ticket", "date", "result"],
}
SEVERITIES = ["low", "medium", "high", "critical"]
MAX_ROWS = 2000
MAX_PROBLEMS = 12


class DataError(ValueError):
    def __init__(self, problems: list[str]):
        super().__init__("; ".join(problems))
        self.problems = problems


@dataclass(frozen=True)
class Ticket:
    id: str
    asset: str
    vuln: str
    title: str
    severity: str
    source_severity: str
    check: str
    opened: date
    status: str
    closed: date | None
    reason: str
    kev_listed: date | None


@dataclass(frozen=True)
class Scan:
    date: date
    asset: str
    login: str
    found: frozenset[str]


@dataclass(frozen=True)
class Asset:
    name: str
    team: str
    pci: bool
    retired: date | None


@dataclass(frozen=True)
class ExceptionRecord:
    ticket: str
    approver: str
    approved: date
    expires: date
    control: str


@dataclass(frozen=True)
class Retest:
    ticket: str
    date: date
    result: str


@dataclass
class Dataset:
    tickets: list[Ticket]
    scans: list[Scan]
    assets: dict[str, Asset]
    exceptions: list[ExceptionRecord]
    retests: list[Retest]


class Row:
    def __init__(self, values: dict):
        self.values = values

    def text(self, key: str, required: bool = True) -> str:
        value = (self.values.get(key) or "").strip()
        if required and not value:
            raise ValueError(f"{key} is empty")
        if len(value) > 200:
            raise ValueError(f"{key} is longer than 200 characters")
        return value

    def day(self, key: str, required: bool = True) -> date | None:
        value = self.text(key, required)
        if not value:
            return None
        if not re.fullmatch(r"(19|20)\d\d-\d\d-\d\d", value):
            raise ValueError(f"{key} must be a date like 2026-11-30, not '{value[:20]}'")
        try:
            return date.fromisoformat(value)
        except ValueError:
            raise ValueError(f"{key} is not a real date: {value}") from None

    def choice(self, key: str, allowed: list[str], required: bool = True) -> str:
        value = self.text(key, required).lower()
        if value and value not in allowed:
            raise ValueError(f"{key} must be one of {', '.join(allowed)}, not '{value[:20]}'")
        return value


def ticket(r: Row) -> Ticket:
    status = r.choice("status", ["open", "closed", "accepted"])
    opened = r.day("opened")
    closed, reason = None, ""
    if status == "closed":
        closed = r.day("closed")
        reason = r.choice("reason", ["fixed", "false_positive", "retired"])
        if closed < opened:
            raise ValueError("closed is before opened")
    return Ticket(r.text("ticket"), r.text("asset"), r.text("vuln"), r.text("title"),
                  r.choice("severity", SEVERITIES), r.choice("source_severity", SEVERITIES),
                  r.choice("check", ["auth", "remote", "manual"]), opened, status, closed, reason,
                  r.day("kev_listed", False))


def scan(r: Row) -> Scan:
    found = frozenset(x for x in re.split(r"[;\s]+", (r.values.get("found") or "").strip()) if x)
    return Scan(r.day("date"), r.text("asset"), r.choice("login", ["yes", "failed", "none"]), found)


def asset(r: Row) -> Asset:
    return Asset(r.text("asset"), r.text("team"), r.choice("pci", ["yes", "no"]) == "yes", r.day("retired", False))


def exception(r: Row) -> ExceptionRecord:
    return ExceptionRecord(r.text("ticket"), r.choice("approver", ["director", "vp", "ciso"]), r.day("approved"),
                           r.day("expires"), r.text("control", False))


def retest(r: Row) -> Retest:
    return Retest(r.text("ticket"), r.day("date"), r.choice("result", ["pass", "fail"]))


BUILDERS = {"tickets": ticket, "scans": scan, "assets": asset, "exceptions": exception, "retests": retest}


def read(name: str, content: str, problems: list[str]) -> list[tuple[int, object]]:
    reader = csv.reader(io.StringIO(content.lstrip("\ufeff"), newline=""))
    out = []
    if not content.strip():
        problems.append(f"{name}: empty. The first line must be: {','.join(HEADERS[name])}")
        return []
    try:
        header = [h.strip().lower() for h in next(reader, [])]
        missing = [h for h in HEADERS[name] if h not in header]
        if missing:
            problems.append(f"{name}: missing column {', '.join(missing)}")
            return []
        for values in reader:
            if not any(v.strip() for v in values):
                continue
            line = reader.line_num
            if len(out) >= MAX_ROWS:
                problems.append(f"{name}: more than {MAX_ROWS} rows")
                break
            if len(values) > len(header):
                problems.append(f"{name} line {line}: more values than columns (quote any value holding a comma)")
                continue
            try:
                out.append((line, BUILDERS[name](Row(dict(zip(header, values))))))
            except ValueError as e:
                problems.append(f"{name} line {line}: {e}")
    except csv.Error as e:
        problems.append(f"{name}: not readable as CSV ({e})")
    return out


def load(files: dict[str, str]) -> Dataset:
    problems: list[str] = []
    rows = {name: read(name, files.get(name, ""), problems) for name in HEADERS}
    for name, key, label in (("tickets", "id", "ticket"), ("assets", "name", "asset")):
        seen = set()
        for line, item in rows[name]:
            value = getattr(item, key)
            if value in seen:
                problems.append(f"{name} line {line}: {label} {value} appears twice")
            seen.add(value)
    if not rows["tickets"] and not problems:
        problems.append("tickets: no rows")
    if problems:
        more = len(problems) - MAX_PROBLEMS
        raise DataError(problems[:MAX_PROBLEMS] + ([f"and {more} more"] if more > 0 else []))
    items = {name: [item for _, item in found] for name, found in rows.items()}
    return Dataset(items["tickets"], items["scans"], {a.name: a for a in items["assets"]},
                   items["exceptions"], items["retests"])
