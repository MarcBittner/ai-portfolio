"""Reads a sign-in export. Only the counts and the five latest sign-ins per system are kept."""
import csv
import io
from collections import defaultdict
from datetime import date, datetime, time, timedelta

from .model import PlanError, SignIn, SignIns, Usage, Workspace

WINDOW_DAYS = 30
RECENT_DAYS = 14
FIRST_PATIENTS = time(8, 0)
MAX_ROWS = 20_000
COLUMNS = ("system", "person", "clinic", "signed_in_at")


def rows_of(text: str, columns: tuple[str, ...], what: str) -> list[tuple[int, dict[str, str]]]:
    text = text.lstrip("\ufeff").strip()
    if not text:
        raise PlanError(f"The {what} is empty.")
    head = text.splitlines()[0]
    reader = csv.reader(io.StringIO(text), delimiter=max(",;\t", key=head.count))
    try:
        rows = [(reader.line_num, r) for r in reader if any(c.strip() for c in r)]
    except csv.Error as e:
        raise PlanError(f"The {what} is not a readable CSV: {e}.") from None
    names = [h.strip().lower() for h in rows[0][1]]
    missing = [c for c in columns if c not in names]
    if missing:
        raise PlanError(f"The {what} needs a first line with the column names. Missing: {', '.join(missing)}.")
    return [(n, dict(zip(names, [c.strip() for c in r]))) for n, r in rows[1:]]


def _when(text: str) -> datetime:
    return datetime.fromisoformat(text).replace(tzinfo=None)


def read(ws: Workspace, text: str) -> tuple[SignIns, list[str]]:
    rows = rows_of(text, COLUMNS, "sign-in export")
    if len(rows) > MAX_ROWS:
        raise PlanError(f"The sign-in export has {len(rows):,} lines. The limit is {MAX_ROWS:,}.")
    known = {s.name.lower(): s.id for s in ws.systems} | {s.id: s.id for s in ws.systems}
    seen: dict[str, list[SignIn]] = defaultdict(list)
    names, problems = {}, []
    for line, r in rows:
        name, person, clinic = (r.get(c, "")[:80] for c in COLUMNS[:3])
        if not name or not person:
            problems.append(f"Line {line}: no system or no person")
            continue
        try:
            at = _when(r.get("signed_in_at", ""))
        except ValueError:
            problems.append(f"Line {line}: '{r.get('signed_in_at', '')[:30]}' is not a date and time")
            continue
        if at.date() > ws.as_of:
            problems.append(f"Line {line}: {at:%Y-%m-%d} is after the plan date")
            continue
        key = known.get(name.lower(), f"?{name.lower()}")
        names.setdefault(key, name)
        seen[key].append(SignIn(person=person, clinic=clinic or "Unknown site", at=at.isoformat(timespec="minutes")))
    if not seen:
        raise PlanError(f"No line of the sign-in export could be read. {problems[0] if problems else ''}".strip())
    found = {k: _summary(names[k], v, ws.as_of) for k, v in seen.items()}
    unlisted = sorted((u for k, u in found.items() if k[0] == "?" and u.people), key=lambda u: -u.people)
    listed = {k: u for k, u in found.items() if k[0] != "?"}
    return SignIns(read_for=ws.as_of, rows=sum(map(len, seen.values())), systems=listed, unlisted=unlisted[:20]), problems


def _summary(name: str, events: list[SignIn], as_of: date) -> Usage:
    events.sort(key=lambda e: (e.at, e.person), reverse=True)
    start, recent_start = (str(as_of - timedelta(d)) for d in (WINDOW_DAYS, RECENT_DAYS))
    window = [e for e in events if e.at >= start]
    recent = [e for e in window if e.at >= recent_start]
    at_clinic: dict[str, set[str]] = defaultdict(set)
    for e in window:
        at_clinic[e.clinic].add(e.person.lower())
    return Usage(
        name=name, people=len({e.person.lower() for e in window}), last=events[0].at,
        clinics={c: len(p) for c, p in sorted(at_clinic.items(), key=lambda x: (-len(x[1]), x[0]))[:500]},
        recent_people=len({e.person.lower() for e in recent}),
        recent_early=sum(datetime.fromisoformat(e.at).time() < FIRST_PATIENTS for e in recent), recent=recent[:5])
