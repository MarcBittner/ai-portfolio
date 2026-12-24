"""Reads the exports. A row that cannot be read is reported with its file and line, never skipped in silence."""
import csv
import io
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from .contract import Contract, Review

MAX_TICKETS, MAX_EVENTS, MAX_PER_TICKET, MAX_ERRORS = 3000, 20_000, 150, 20
REPORTED = {"met", "missed", "excluded", ""}


@dataclass
class Event:
    at: datetime
    by: str
    kind: str
    value: str
    ref: str


@dataclass
class Ticket:
    id: str
    opened: datetime
    priority: str
    requester: str
    summary: str
    reported_response: str
    reported_resolution: str
    events: list[Event] = field(default_factory=list)


def error(file: str, line: int, message: str) -> dict:
    return {"file": file, "line": line, "message": message}


def table(file: str, text: str, columns: list[str], limit: int, errors: list[dict]):
    """Yields (line, row) with trimmed cells. Column order and extra columns do not matter."""
    reader = csv.reader(io.StringIO(text.lstrip("\ufeff")))
    try:
        head = [h.strip().lower() for h in next(reader, [])]
        missing = [c for c in columns if c not in head]
        if missing:
            errors.append(error(file, 1, f"missing column: {', '.join(missing)}"))
            return
        count = 0
        for cells in reader:
            if not any(c.strip() for c in cells):
                continue
            count += 1
            if count > limit:
                errors.append(error(file, reader.line_num, f"more than {limit:,} rows"))
                return
            if len(cells) > len(head):
                errors.append(error(file, reader.line_num, "more cells than the header has; quote text with commas"))
                continue
            cells += [""] * (len(head) - len(cells))
            yield reader.line_num, dict(zip(head, (c.strip() for c in cells), strict=True))
    except csv.Error as e:
        errors.append(error(file, reader.line_num, f"not readable as CSV: {e}"))


def parse_tickets(tickets_csv: str, events_csv: str, contract: Contract, review: Review):
    errors: list[dict] = []
    cal = contract.calendar()
    tickets: dict[str, Ticket] = {}
    lost: set[str] = set()
    first = cal.local(f"{review.first - timedelta(days=366)}T00:00")
    end = cal.local(f"{review.today + timedelta(days=1)}T00:00")

    def when(file, line, text):
        try:
            at = cal.local(text)
        except (ValueError, OverflowError):
            errors.append(error(file, line, f"'{text}' is not a time; write 2026-11-03 09:15"))
            return None
        if not first <= at < end:
            errors.append(error(file, line, f"{text} is after the review date or more than a year before the month"))
            return None
        return at

    columns = ["ticket", "opened", "priority", "requester", "summary", "reported_response", "reported_resolution"]
    for line, row in table("tickets", tickets_csv, columns, MAX_TICKETS, errors):
        before = len(errors)
        tid, priority = row["ticket"], row["priority"].upper()
        if not tid:
            errors.append(error("tickets", line, "no ticket number"))
        elif tid in tickets or tid in lost:
            errors.append(error("tickets", line, f"{tid} appears twice"))
        if priority not in contract.targets:
            errors.append(error("tickets", line, f"priority '{row['priority']}' is not P1, P2, P3 or P4"))
        reported = [row[c].lower() for c in columns[5:]]
        if not set(reported) <= REPORTED:
            errors.append(error("tickets", line, "a reported result is met, missed, excluded or empty"))
        opened = when("tickets", line, row["opened"])
        if len(errors) == before:
            tickets[tid] = Ticket(tid, opened, priority, row["requester"], row["summary"], *reported)
        else:
            lost.add(tid)

    if errors and not tickets and not lost:
        return [], errors  # Without a readable ticket list every event row would be reported as well.
    per = Counter()
    for line, row in table("events", events_csv, ["ticket", "at", "by", "event", "value", "ref"], MAX_EVENTS, errors):
        t = tickets.get(row["ticket"])
        if not t:
            if row["ticket"] not in lost:
                errors.append(error("events", line, f"{row['ticket'] or 'an empty number'} is not in the ticket list"))
            continue
        per[t.id] += 1
        if per[t.id] > MAX_PER_TICKET:
            if per[t.id] == MAX_PER_TICKET + 1:
                errors.append(error("events", line, f"{t.id} has more than {MAX_PER_TICKET} events"))
            continue
        by, kind, value = row["by"].lower(), row["event"].lower(), row["value"]
        at = when("events", line, row["at"])
        if by not in {"system", "tech", "user", "it"}:
            errors.append(error("events", line, f"'{row['by']}' is not system, tech, user or it"))
        elif kind not in {"message", "status", "priority"}:
            errors.append(error("events", line, f"'{row['event']}' is not message, status or priority"))
        elif kind == "status" and not value:
            errors.append(error("events", line, "a status event needs the new status"))
        elif kind == "priority" and value.upper() not in contract.targets:
            errors.append(error("events", line, f"priority '{value}' is not P1, P2, P3 or P4"))
        elif at and at < t.opened:
            errors.append(error("events", line, f"{t.id} has an event before it was opened"))
        elif at:
            t.events.append(Event(at, by, kind, value.upper() if kind == "priority" else value, row["ref"]))
    for t in tickets.values():
        t.events.sort(key=lambda e: e.at)
    return list(tickets.values()), errors
