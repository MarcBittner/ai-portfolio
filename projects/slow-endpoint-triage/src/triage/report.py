"""Partner totals report in three stages, each measured the same way."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Protocol


class PartnerStore(Protocol):
    queries: int

    def has_index(self) -> bool: ...
    def set_index(self, on: bool) -> None: ...
    def partners(self) -> list[tuple[int, str]]: ...
    def events_for(self, partner_id: int) -> list[tuple[int, int]]: ...
    def totals(self) -> list[tuple[int, str, int, int]]: ...


STAGES = {
    "naive": "One query per partner, no index on the join column",
    "indexed": "Same one-query-per-partner code, index added on event.partner_id",
    "single": "One grouped query, index kept",
}


@dataclass
class Run:
    stage: str
    description: str
    ms: float
    queries: int
    rows: list[tuple[int, str, int, int]]


def _naive(store: PartnerStore) -> list[tuple[int, str, int, int]]:
    out = []
    for pid, name in store.partners():
        events = store.events_for(pid)
        out.append((pid, name, len(events), sum(c for _, c in events)))
    return out


def run_stage(store: PartnerStore, stage: str) -> Run:
    if stage not in STAGES:
        raise KeyError(stage)
    store.set_index(stage != "naive")
    before = store.queries
    t = time.perf_counter()
    rows = store.totals() if stage == "single" else _naive(store)
    ms = (time.perf_counter() - t) * 1000
    return Run(stage, STAGES[stage], round(ms, 2), store.queries - before, rows)
