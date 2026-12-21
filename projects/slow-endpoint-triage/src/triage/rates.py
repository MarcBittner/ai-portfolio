"""Commission-rate lookup: which rate window covers an event's timestamp."""

from __future__ import annotations

import time
from bisect import bisect_right
from dataclasses import dataclass


@dataclass
class Lookup:
    mode: str
    ms: float
    comparisons: int
    commission_cents: int


def commission_scan(rates: list[tuple[int, int, int, float]], events: list[tuple[int, int, int]]) -> tuple[int, int]:
    comparisons = 0
    total = 0.0
    for pid, ts, cents in events:
        for rpid, start, end, pct in rates:
            comparisons += 1
            if rpid == pid and start <= ts < end:
                total += cents * pct
                break
    return round(total), comparisons


def commission_bisect(rates: list[tuple[int, int, int, float]], events: list[tuple[int, int, int]]) -> tuple[int, int]:
    by_partner: dict[int, tuple[list[int], list[tuple[int, float]]]] = {}
    for pid, start, end, pct in rates:
        starts, spans = by_partner.setdefault(pid, ([], []))
        starts.append(start)
        spans.append((end, pct))
    comparisons = 0
    total = 0.0
    for pid, ts, cents in events:
        starts, spans = by_partner[pid]
        i = bisect_right(starts, ts) - 1
        comparisons += max(1, len(starts).bit_length())
        if i >= 0 and ts < spans[i][0]:
            total += cents * spans[i][1]
    return round(total), comparisons


def run_lookup(mode: str, rates, events) -> Lookup:
    fn = {"scan": commission_scan, "bisect": commission_bisect}[mode]
    t = time.perf_counter()
    cents, comparisons = fn(rates, events)
    return Lookup(mode, round((time.perf_counter() - t) * 1000, 2), comparisons, cents)
