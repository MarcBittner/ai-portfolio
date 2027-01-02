"""Last season again with one change.

Each step keeps its own recorded number of days. Only its start moves, and what depends on it
moves along. A step that was never finished has no known length: without a middle value it stays
open, so the result is "for sure"; with the office's middle values it is "up to".
"""
from datetime import timedelta

from .model import SAIL, silent

CHANGES = {
    "nothing": "nothing",
    "check-first": "start the license check on the day of application, not after the interview",
    "one-form": "one reference form that all three offices accept",
    "weeks-first": "ask for the free weeks on the first form, not at the end",
}
MOVED_STEP = {"check-first": 3, "one-form": 4, "weeks-first": 5}


def lengths(record):
    before = [record.start, *record.ends[:-1]]
    return [(end - start).days if end and start else None for start, end in zip(before, record.ends)]


def later_of(a, b):
    return max(a, b) if a and b else None


def moved(record, change, middle=None):
    """The day each step would have ended: never before the step ahead of it."""
    length = lengths(record)
    recorded_start = [record.start, *record.ends[:-1]]
    out = []
    for number in range(1, 6):
        previous = out[-1] if out else record.start
        start = previous
        if change == "check-first" and number == 3:
            start = record.start
        elif change == "one-form" and number == 4:
            # References are asked on the day of the interview, beside the license check.
            start = out[1]
        elif change == "weeks-first" and number == 5:
            start = record.start
        days = length[number - 1]
        if days is None and middle and start and not (number == 5 and record.later):
            before = recorded_start[number - 1]
            if before is None or start < before:
                days = middle[number - 1]
        end = start + timedelta(days=days) if start and days is not None else None
        if number == 1:
            out.append(end)
        else:
            out.append(later_of(end, previous))
    return out


def ready(record, change, middle=None):
    """The day she is ready under this change, if that is in time for the ship; else None."""
    day = moved(record, change, middle)[-1]
    if day is None or day > SAIL:
        return None
    on_record = record.ends[-1]
    if on_record and on_record <= SAIL and (not record.gave_up or on_record < record.gave_up):
        return day
    if record.gave_up and day >= record.gave_up:
        return None
    # Nobody heard from her after that day, so it is not sure she would still have been there.
    if middle is None and silent(record) and day > record.heard:
        return None
    return day
