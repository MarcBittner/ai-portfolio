"""Reads the exports and tests every record against the written rule of its control."""

import csv
import io
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta

MAX_ROWS = {"contracts": 200}  # each plan is weighed against each contract
OTHER_ROWS = 20_000


class BadFile(ValueError):
    pass


@dataclass(frozen=True)
class Item:
    control: str
    id: str
    day: date  # the day that decides whether the record falls into the audit window
    ok: bool
    reason: str = ""
    what: str = ""
    pending: bool = False  # due after today and not done: fails unless someone does it


@dataclass(frozen=True)
class Control:
    id: str
    name: str
    rule: str
    criteria: str
    iso: str
    fix: str
    days: float  # engineering days
    lead: int  # calendar days until the fix works
    qualifies: bool  # a failed test costs the clean opinion


CONTROLS = [
    Control(
        "CHG-1",
        "Second person approves each change",
        "Someone other than the author approves before deploy. An emergency change may be approved up to "
        "2 working days later.",
        "SOC 2 CC8.1",
        "ISO 27001 A.8.32",
        "Require approval on every repository by policy, not by hand",
        4,
        7,
        True,
    ),
    Control(
        "CHG-2",
        "Security scan passes before deploy",
        "The code scan has passed before the change is deployed.",
        "SOC 2 CC8.1, CC7.1",
        "ISO 27001 A.8.29",
        "Put the scan step in the shared pipeline and block on it",
        6,
        14,
        True,
    ),
    Control(
        "ACC-1",
        "Leavers lose access in 24 hours",
        "All access is removed within 24 hours of the leaving time.",
        "SOC 2 CC6.2, CC6.3",
        "ISO 27001 A.5.18",
        "Feed the contractor list into the account system",
        8,
        21,
        True,
    ),
    Control(
        "VUL-1",
        "Security findings fixed on time",
        "Critical in 7 days, high in 30. A risk acceptance counts only if signed before the deadline.",
        "SOC 2 CC7.1",
        "ISO 27001 A.8.8",
        "Clear findings that near their deadline, one engineer for two weeks",
        10,
        14,
        True,
    ),
    Control(
        "VEN-1",
        "Vendors reviewed once a year",
        "The yearly review is done by its due date.",
        "SOC 2 CC9.2",
        "ISO 27001 A.5.22",
        "Do the reviews that are still due",
        2,
        10,
        False,
    ),
]
BY_ID = {c.id: c for c in CONTROLS}

FILES = {
    "changes": ["id", "repo", "author", "approver", "approved_at", "deployed_at", "scan", "scan_at", "emergency"],
    "leavers": ["id", "person", "left_at", "removed_at"],
    "findings": ["id", "title", "severity", "found_at", "fixed_at", "accepted_at"],
    "vendors": ["id", "vendor", "due_at", "reviewed_at"],
    "contracts": ["customer", "yearly_usd", "needs_by", "no_gap", "clean_opinion"],
}
NAMES = {
    "changes": "Changes",
    "leavers": "Leavers",
    "findings": "Findings",
    "vendors": "Vendors",
    "contracts": "Contracts",
}


class Table:
    def __init__(self, key: str, text: str):
        self.name = NAMES[key]
        limit = MAX_ROWS.get(key, OTHER_ROWS)
        reader = csv.DictReader(io.StringIO(text.lstrip("\ufeff")), strict=True)
        try:
            head = [h.strip().lower() for h in reader.fieldnames or []]
            reader.fieldnames = head
            missing = [c for c in FILES[key] if c not in head]
            if missing:
                raise BadFile(f"{self.name}: the first line needs a column named {missing[0]}")
            self.rows = []
            for row in reader:
                clean = {k: (v or "").strip() for k, v in row.items() if isinstance(k, str) and not isinstance(v, list)}
                if any(clean.values()):
                    self.rows.append((reader.line_num, clean))
                if len(self.rows) > limit:
                    raise BadFile(f"{self.name}: more than {limit:,} rows")
        except csv.Error as e:
            raise BadFile(f"{self.name}, line {reader.line_num}: {e}") from None
        seen = set()
        for line, row in self.rows:
            key_ = row[FILES[key][0]]
            if not key_:
                raise BadFile(f"{self.name}, line {line}: {FILES[key][0]} is missing")
            if key_ in seen:
                raise BadFile(f"{self.name}, line {line}: {key_[:40]} is listed twice")
            seen.add(key_)

    def fail(self, line: int, why: str):
        raise BadFile(f"{self.name}, line {line}: {why}")

    def when(self, line: int, row: dict, column: str, needed: bool = False) -> datetime | None:
        text = row[column]
        if not text:
            if needed:
                self.fail(line, f"{column} is missing")
            return None
        try:
            t = datetime.fromisoformat(text)
        except ValueError:
            self.fail(line, f"{column} must look like 2026-03-02 or 2026-03-02T14:05Z")
        if not 2000 <= t.year <= 2100:
            self.fail(line, f"{column} is not a year from 2000 to 2100")
        return t.replace(tzinfo=UTC) if t.tzinfo is None else t.astimezone(UTC)

    def yes(self, line: int, row: dict, column: str) -> bool:
        v = row[column].lower()
        if v not in ("yes", "no", ""):
            self.fail(line, f"{column} must be yes or no")
        return v == "yes"


def add_working_days(t: datetime, n: int) -> datetime:
    while n:
        t += timedelta(days=1)
        if t.weekday() < 5:
            n -= 1
    return t


def span(d: timedelta) -> str:
    hours = d.total_seconds() / 3600
    if hours < 1:
        return f"{max(1, round(hours * 60))} min"
    if hours >= 48:
        return f"{round(hours / 24)} days"
    h, m = divmod(round(hours * 60), 60)
    return f"{h} h {m} min" if m else f"{h} h"


def days(n: int) -> str:
    return f"{n} day{'' if n == 1 else 's'}"


def approval(author: str, approver: str, approved: datetime | None, deployed: datetime, emergency: bool) -> str:
    """Why a change breaks CHG-1, or an empty string."""
    if not approver or approved is None:
        return "Nobody approved it"
    if approver.lower() == author.lower():
        return "Approved by its own author"
    if approved <= deployed:
        return ""
    if not emergency:
        return f"Approved {span(approved - deployed)} after deploy"
    if approved <= add_working_days(deployed, 2):
        return ""
    return f"Emergency change, approved {span(approved - deployed)} later, not within 2 working days"


def changes(t: Table, today: date) -> list[Item]:
    out = []
    for line, r in t.rows:
        deployed = t.when(line, r, "deployed_at", needed=True)
        if deployed.date() > today:
            t.fail(line, "deployed_at is later than today's date on this page")
        why = approval(
            r["author"], r["approver"], t.when(line, r, "approved_at"), deployed, t.yes(line, r, "emergency")
        )
        what = f"{r['repo']}, by {r['author'] or 'unknown'}"
        out.append(Item("CHG-1", r["id"], deployed.date(), not why, why, what))
        scan, at = r["scan"].lower(), t.when(line, r, "scan_at")
        if scan not in ("pass", "fail", "skipped", ""):
            t.fail(line, "scan must be pass, fail or skipped")
        if scan == "fail":
            why = "Deployed although the scan failed"
        elif scan != "pass":
            why = "The scan did not run"
        elif at is None:
            why = "No time on record for the scan"
        elif at > deployed:
            why = f"Scanned {span(at - deployed)} after deploy"
        else:
            why = ""
        out.append(Item("CHG-2", r["id"], deployed.date(), not why, why, what))
    return out


def leavers(t: Table, today: date) -> list[Item]:
    out = []
    now = datetime(today.year, today.month, today.day, tzinfo=UTC) + timedelta(days=1)
    for line, r in t.rows:
        left, removed = t.when(line, r, "left_at", needed=True), t.when(line, r, "removed_at")
        limit = left + timedelta(hours=24)
        if removed is None and now <= limit:
            continue  # the 24 hours are still running
        if removed is None:
            why = "Access is still open"
        elif removed > limit:
            why = f"Access removed after {span(removed - left)}"
        else:
            why = ""
        out.append(Item("ACC-1", r["id"], left.date(), not why, why, r["person"]))
    return out


LIMITS = {"critical": 7, "high": 30}


def findings(t: Table, today: date) -> list[Item]:
    """The deadline is the day that counts: before it, a finding has not been tested yet."""
    out = []
    for line, r in t.rows:
        severity = r["severity"].lower()
        if severity not in LIMITS:
            if severity in ("medium", "low"):
                continue
            t.fail(line, "severity must be critical, high, medium or low")
        found = t.when(line, r, "found_at", needed=True)
        deadline = found.date() + timedelta(days=LIMITS[severity])
        fixed, accepted = t.when(line, r, "fixed_at"), t.when(line, r, "accepted_at")
        if deadline >= today:
            continue
        if (fixed and fixed.date() <= deadline) or (accepted and accepted.date() <= deadline):
            why = ""
        elif accepted:
            why = f"Risk accepted {days((accepted.date() - deadline).days)} after the deadline"
        elif fixed:
            why = f"Fixed {days((fixed.date() - deadline).days)} late"
        else:
            why = f"Open, {days((today - deadline).days)} past its deadline"
        out.append(Item("VUL-1", r["id"], deadline, not why, why, f"{severity.capitalize()}: {r['title']}"))
    return out


def vendors(t: Table, today: date) -> list[Item]:
    out = []
    for line, r in t.rows:
        due, done = t.when(line, r, "due_at", needed=True).date(), t.when(line, r, "reviewed_at")
        if done and done.date() <= due:
            why = ""
        elif due >= today:
            why = f"Due {due:%-d %b}, not done yet"
        elif done:
            why = f"Reviewed {days((done.date() - due).days)} late"
        else:
            why = f"Not reviewed, {days((today - due).days)} overdue"
        out.append(Item("VEN-1", r["id"], due, not why, why, r["vendor"], pending=bool(why) and due >= today))
    return out


@dataclass(frozen=True)
class Contract:
    customer: str
    yearly: float
    needs_by: date | None
    no_gap: bool
    clean_opinion: bool


def contracts(t: Table) -> list[Contract]:
    out = []
    for line, r in t.rows:
        try:
            yearly = float(r["yearly_usd"].replace(",", ""))
        except ValueError:
            yearly = -1
        if not 0 <= yearly <= 1e12:
            t.fail(line, "yearly_usd must be a number, zero or more")
        by = t.when(line, r, "needs_by")
        out.append(
            Contract(
                r["customer"],
                yearly,
                by.date() if by else None,
                t.yes(line, r, "no_gap"),
                t.yes(line, r, "clean_opinion"),
            )
        )
    return out


def read_all(files: dict[str, str], today: date) -> tuple[list[Item], list[Contract]]:
    items = []
    for key, reader in [("changes", changes), ("leavers", leavers), ("findings", findings), ("vendors", vendors)]:
        items += reader(Table(key, files[key]), today)
    return items, contracts(Table("contracts", files["contracts"]))
