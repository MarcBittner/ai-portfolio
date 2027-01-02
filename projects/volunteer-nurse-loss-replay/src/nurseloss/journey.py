"""One application's history as five steps, and where it stood on sailing day."""

from dataclasses import dataclass
from datetime import date, timedelta

from .records import Record
from .statuses import LEVEL, STEPS, TABLE

SAILING = date(2026, 11, 16)
SILENT_AFTER = timedelta(days=60)


@dataclass
class Reading:
    record: Record
    ends: dict  # step -> the day it was finished, also after sailing day
    gave_up: date | None
    sent_back: date | None  # the first day a reference arrived on another form
    unknown: list  # status words the table does not hold
    left_out: str | None
    step: str  # the step not finished on sailing day; "dates" when ready
    outcome: str  # ready, gave_up, waiting or silent

    @property
    def last_sign(self) -> date:
        return self.record.heard or self.record.created


def read(record: Record) -> Reading:
    table = TABLE[record.office]
    # Only the last word of a day stands: a status set back and forward again the same day never happened.
    days: dict[date, str] = {}
    unknown = []
    for day, word in record.history:
        days[day] = word
        if word not in table:
            unknown.append(word)
    ends: dict[str, date] = {}
    gave_up = sent_back = None
    latest_known = True
    for day, word in sorted(days.items()):
        state = table.get(word)
        if day <= SAILING:
            latest_known = state is not None
        if state is None:
            continue
        if state == "withdrawn":
            # Coming back is a new application; later lines only tell how long a step took.
            if day <= SAILING and gave_up is None:
                gave_up = day
            continue
        if state == "sent_back" and sent_back is None:
            sent_back = day
        for step in STEPS[: LEVEL[state]]:
            ends.setdefault(step, day)
    left_out = "not a nurse" if record.role != "Nurse" else None if latest_known else "status not known"

    stop = gave_up or SAILING
    open_steps = [s for s in STEPS if s not in ends or ends[s] > stop]
    step = open_steps[0] if open_steps else "dates"
    if gave_up:
        outcome = "gave_up"
    elif not open_steps:
        outcome = "ready"
    else:
        outcome = "waiting" if (record.heard or record.created) >= SAILING - SILENT_AFTER else "silent"
    return Reading(record, ends, gave_up, sent_back, unknown, left_out, step, outcome)
