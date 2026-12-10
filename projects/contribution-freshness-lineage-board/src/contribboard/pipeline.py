"""A small event-sourced contribution pipeline, simulated minute by minute.

payroll event log -> loader -> warehouse table -> daily model -> recordkeeper feed
"""

from __future__ import annotations

import random
from dataclasses import dataclass

MINUTES = 60
BASE_RATE = 20
BATCH_PER_TASK = 30
MAX_TASKS = 6
FRESHNESS_SLO_MIN = 5
MODEL_EVERY = 3
FEED_EVERY = 5

SCENARIOS = {
    "steady": "A normal payroll hour",
    "redelivery": "The payroll vendor sends a batch twice",
    "crash": "The loader dies after writing, before saving its place",
    "surge": "Month-end: events arrive four times faster",
    "new_column": "Upstream adds a beneficiary SSN column",
}

EMPLOYERS = ["Northfield Dental", "Harbor Bakery", "Quill Design", "Mesa Freight",
             "Juniper Clinic", "Copperline Electric"]


@dataclass(frozen=True)
class Event:
    event_id: str
    minute: int
    employer: str
    participant: str
    ssn: str
    cents: int


def events(scenario: str, seed: int = 7) -> list[Event]:
    rng = random.Random(seed)
    out: list[Event] = []
    for minute in range(MINUTES):
        rate = BASE_RATE * 4 if scenario == "surge" and 10 <= minute < 30 else BASE_RATE
        for _ in range(rate):
            n = len(out)
            out.append(Event(
                f"ev-{n:05d}", minute, rng.choice(EMPLOYERS), f"p-{rng.randrange(400):03d}",
                f"{rng.randrange(900, 999)}-{rng.randrange(10, 99)}-{rng.randrange(1000, 9999)}",
                rng.randrange(2_500, 90_000),
            ))
    return out


def run(scenario: str, safeguards: bool) -> dict:
    if scenario not in SCENARIOS:
        raise ValueError(f"unknown scenario {scenario}")
    source = events(scenario)
    log: list[Event] = []
    offset = 0
    table: list[Event] = []
    seen: set[str] = set()
    lag_series, task_series = [], []
    task_minutes = 0
    skipped = 0
    notes: list[str] = []
    model_at = feed_at = 0
    by_minute: dict[int, list[Event]] = {}
    for e in source:
        by_minute.setdefault(e.minute, []).append(e)

    def write(batch: list[Event]) -> int:
        dropped = 0
        for e in batch:
            if safeguards and e.event_id in seen:
                dropped += 1
                continue
            seen.add(e.event_id)
            table.append(e)
        return dropped

    minute = 0
    while minute < MINUTES:
        log.extend(by_minute.get(minute, []))
        if scenario == "redelivery" and minute == 20:
            again = [e for e in source if 15 <= e.minute < 19]
            log.extend(again)
            notes.append(f"12:20 payroll vendor redelivered {len(again)} events")
        backlog = len(log) - offset
        tasks = 1
        if safeguards:
            tasks = min(MAX_TASKS, max(1, -(-backlog // BATCH_PER_TASK)))
        task_minutes += tasks
        batch = log[offset:offset + tasks * BATCH_PER_TASK]
        if scenario == "crash" and minute == 25:
            skipped += write(batch)
            notes.append(f"12:25 loader killed after writing {len(batch)} rows; offset not saved")
        else:
            skipped += write(batch)
            offset += len(batch)
        waiting = log[offset:]
        lag = minute - min(e.minute for e in waiting) if waiting else 0
        lag_series.append(max(lag, 0))
        task_series.append(tasks)
        if minute % MODEL_EVERY == 0:
            model_at = minute
        if minute % FEED_EVERY == 0:
            feed_at = model_at
        minute += 1

    ledger = sum(e.cents for e in source)
    loaded = sum(e.cents for e in table)
    ids = [e.event_id for e in table]
    duplicates = len(ids) - len(set(ids))
    pending = len({e.event_id for e in log[offset:]} - set(ids))
    peak_lag = max(lag_series)
    if skipped:
        notes.append(f"idempotency key dropped {skipped} events already loaded")
    if duplicates:
        notes.append(f"warehouse holds {duplicates} duplicate event ids")
    if peak_lag > FRESHNESS_SLO_MIN:
        notes.append(f"loader fell {peak_lag} minutes behind (promise: {FRESHNESS_SLO_MIN})")
    end_lag = lag_series[-1]
    return {
        "scenario": scenario,
        "title": SCENARIOS[scenario],
        "safeguards": safeguards,
        "notes": notes,
        "events": len(source),
        "rows": len(table),
        "duplicates": duplicates,
        "pending": pending,
        "redundant_skipped": skipped,
        "ledger_cents": ledger,
        "loaded_cents": loaded,
        "drift_cents": loaded - ledger,
        "peak_lag_min": peak_lag,
        "end_lag_min": end_lag,
        "slo_min": FRESHNESS_SLO_MIN,
        "lag_series": lag_series,
        "task_series": task_series,
        "task_minutes": task_minutes,
        "stale": {
            "warehouse.contributions": end_lag,
            "model.daily_contributions": end_lag + (MINUTES - 1 - model_at),
            "feed.recordkeeper": end_lag + (MINUTES - 1 - feed_at),
        },
    }
