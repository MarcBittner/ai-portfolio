from dataclasses import dataclass
from datetime import date, timedelta

SAIL = date(2026, 11, 16)
TODAY = date(2027, 1, 4)
SILENT_AFTER = timedelta(days=60)
STEPS = ["applied", "interview", "license checked", "references in", "ready to sail"]
READY = len(STEPS) + 1


@dataclass
class Record:
    """One application, reduced to the day each of the five steps ended (None: never)."""

    app: str
    contact: str
    office: str
    start: date
    ends: list
    gave_up: date | None
    later: bool
    heard: date
    register: str = ""
    license: str = ""


def step_at(ends, day):
    """The first step still open on that day; READY when none is."""
    for number, end in enumerate(ends, 1):
        if end is None or end > day:
            return number
    return READY


def silent(record):
    return record.gave_up is None and record.heard < SAIL - SILENT_AFTER
