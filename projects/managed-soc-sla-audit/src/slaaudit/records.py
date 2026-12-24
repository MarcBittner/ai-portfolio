"""The two exports the audit reads: the provider's monthly report and the joined event log."""
import csv
import io
import math
from dataclasses import dataclass
from datetime import UTC, datetime

from .contract import CHANNELS, SEVERITIES
from .errors import InputError

CASE_COLUMNS = ["case", "alert_type", "severity", "asset", "asset_class", "data", "reported_triage",
                "reported_escalate", "reported_met"]
EVENT_COLUMNS = ["case", "time", "by", "event", "detail", "reference", "proof"]
VERDICTS = ("benign", "incident")
# Who may record what, and which details each event accepts (None: free text).
EVENTS: dict[tuple[str, str], tuple[str, ...] | None] = {
    ("siem", "alert_fired"): None,
    ("provider", "case_opened"): None,
    ("provider", "automatic_ack"): None,
    ("provider", "analyst_started"): None,
    ("provider", "clock_paused"): None,
    ("provider", "clock_resumed"): None,
    ("provider", "finding"): None,
    ("provider", "severity_changed"): SEVERITIES,
    ("provider", "escalated"): CHANNELS,
    ("provider", "closed"): VERDICTS,
    ("us", "question_received"): None,
    ("us", "answered"): None,
    ("us", "acknowledged"): None,
    ("us", "contained"): None,
    ("us", "reopened"): None,
    ("us", "closed"): VERDICTS,
}
MAX_CASES, MAX_EVENTS = 1000, 12_000


@dataclass(frozen=True)
class Case:
    id: str
    alert_type: str
    severity: str
    asset: str
    asset_class: str
    data: str
    reported_triage: int | None
    reported_escalate: int | None
    reported_met: bool


@dataclass(frozen=True)
class Event:
    case: str
    time: datetime
    by: str
    event: str
    detail: str = ""
    reference: str = ""
    proof: str = ""


def _rows(text: str, columns: list[str], what: str, limit: int):
    reader = csv.DictReader(io.StringIO(text.lstrip("\ufeff").strip()), skipinitialspace=True)
    try:
        header = [(h or "").strip().lower() for h in reader.fieldnames or []]
        missing = [c for c in columns if c not in header]
        if missing:
            raise InputError(f"{what}: column {', '.join(missing)} is missing")
        reader.fieldnames = header
        count = 0
        for row in reader:
            count += 1
            if count > limit:
                raise InputError(f"{what}: more than {limit:,} rows")
            yield reader.line_num, {c: (row[c] or "").strip()[:200] for c in columns}
    except csv.Error as e:
        raise InputError(f"{what}, line {reader.line_num}: {e}") from e
    if not count:
        raise InputError(f"{what}: no rows")


def _minutes(value: str, where: str) -> int | None:
    if not value:
        return None
    try:
        n = float(value)
    except ValueError:
        n = math.nan
    if not 0 <= n < 1e7:
        raise InputError(f"{where} must be a number of minutes or empty")
    return math.ceil(n)


def parse_time(value: str, where: str) -> datetime:
    try:
        t = datetime.fromisoformat(value)
    except ValueError:
        raise InputError(f"{where}: time must look like 2026-11-14T02:31:00Z") from None
    if t.tzinfo is None:
        raise InputError(f"{where}: time {value} has no time zone. Add Z or an offset such as -05:00")
    if not 2000 <= t.year <= 2100:
        raise InputError(f"{where}: time {value} is outside 2000 to 2100")
    return t.astimezone(UTC)


def parse_cases(text: str) -> dict[str, Case]:
    cases = {}
    for n, r in _rows(text, CASE_COLUMNS, "Monthly report", MAX_CASES):
        at = f"Monthly report, line {n}: "
        severity, met = r["severity"].lower(), r["reported_met"].lower()
        if not r["case"] or not r["alert_type"]:
            raise InputError(f"{at}case and alert_type are needed")
        if r["case"] in cases:
            raise InputError(f"{at}case {r['case']} is listed twice")
        if severity not in SEVERITIES:
            raise InputError(f"{at}severity must be one of {', '.join(SEVERITIES)}")
        if met not in ("yes", "no"):
            raise InputError(f"{at}reported_met must be yes or no")
        cases[r["case"]] = Case(r["case"], r["alert_type"], severity, r["asset"], r["asset_class"].lower(),
                                r["data"].lower(), _minutes(r["reported_triage"], at + "reported_triage"),
                                _minutes(r["reported_escalate"], at + "reported_escalate"), met == "yes")
    return cases


def make_event(row: dict, known: set[str], where: str) -> Event:
    by, name, detail, proof = row["by"].lower(), row["event"].lower(), row["detail"], row["proof"].lower()
    if row["case"] not in known:
        raise InputError(f"{where}: case {row['case'] or '(empty)'} is not in the monthly report")
    if (by, name) not in EVENTS:
        raise InputError(f"{where}: {by or 'nobody'} cannot record {name or 'an empty event'}")
    allowed = EVENTS[by, name]
    if allowed:
        detail = detail.lower()
        if detail not in allowed:
            raise InputError(f"{where}: detail of {name} must be one of {', '.join(allowed)}")
    if proof not in ("", "claimed", "confirmed"):
        raise InputError(f"{where}: proof must be empty, claimed or confirmed")
    return Event(row["case"], parse_time(row["time"], where), by, name, detail, row["reference"], proof)


def parse_events(text: str, known: set[str]) -> list[Event]:
    return [make_event(r, known, f"Event log, line {n}")
            for n, r in _rows(text, EVENT_COLUMNS, "Event log", MAX_EVENTS)]
