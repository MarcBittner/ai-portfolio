"""Last season again with one thing changed.

Every step keeps the days the history gives it; only its start moves, and what depends on it moves along.
A step that was never finished has no known length: such a nurse is never "sure". She is "up to" when the
middle length of finished steps in her own office would have been enough.
"""

from dataclasses import dataclass
from datetime import date, timedelta
from statistics import median

from .journey import SAILING, Reading
from .statuses import STEPS

CHANGES = ("none", "early_check", "one_form", "weeks_first")


@dataclass
class Replayed:
    sure: bool
    up_to: bool
    ready: date | None  # the day she would be ready, by known lengths where all are known
    spans: dict  # step -> (first day, last day)

    @property
    def counts(self) -> tuple[bool, bool]:
        return self.sure, self.up_to


def length(reading: Reading, step: str, change: str) -> int | None:
    """Days this step took, or None when it was never finished."""
    before = [reading.record.created] + [reading.ends.get(s) for s in STEPS]
    i = STEPS.index(step)
    start, end = before[i], before[i + 1]
    if change == "one_form" and step == "references" and reading.sent_back:
        # With one form for all, the first reference that came in would have counted.
        end = reading.sent_back
    if start is None or end is None:
        return None
    return (end - start).days


def medians(readings: list[Reading], change: str) -> dict:
    found: dict[tuple, list] = {}
    for r in readings:
        for step in STEPS:
            days = length(r, step, change)
            if days is not None:
                found.setdefault((r.record.office, step), []).append(days)
    return {key: int(median(values)) for key, values in found.items()}


def timeline(reading: Reading, change: str, middle: dict | None) -> dict | None:
    """When each step would start and end. Without `middle`, None as soon as one length is unknown."""
    days = {}
    for step in STEPS:
        days[step] = length(reading, step, change)
        if days[step] is None:
            if middle is None:
                return None
            days[step] = middle.get((reading.record.office, step), 0)
    spans: dict[str, tuple] = {}

    def run(step: str, start: date) -> date:
        spans[step] = (start, start + timedelta(days=days[step]))
        return spans[step][1]

    form = run("form", reading.record.created)
    interview = run("interview", form)
    license_ = run("license", form if change == "early_check" else interview)
    references = run("references", max(interview, license_))
    run("dates", form if change == "weeks_first" else references)
    return spans


def ready_day(spans: dict) -> date:
    return max(spans["references"][1], spans["dates"][1])


def replay(reading: Reading, change: str, middle: dict) -> Replayed:
    known = timeline(reading, change, None)
    guessed = known or timeline(reading, change, middle)
    if reading.outcome == "ready":
        # No change here starts a step later, so a nurse who was ready stays ready.
        return Replayed(True, True, min(ready_day(guessed), reading.ends["dates"]), guessed)
    # Giving up, or falling silent, happens on the day it happened, unless she is ready before it.
    stop = reading.gave_up or (reading.last_sign if reading.outcome == "silent" else None)

    def in_time(day: date) -> bool:
        return day <= SAILING and (stop is None or day < stop)

    if change == "none":
        return Replayed(False, False, ready_day(known) if known else None, guessed)
    sure = known is not None and in_time(ready_day(known))
    moved = ready_day(guessed) < ready_day(timeline(reading, "none", middle))
    up_to = sure or (moved and in_time(ready_day(guessed)))
    return Replayed(sure, up_to, ready_day(guessed), guessed)
