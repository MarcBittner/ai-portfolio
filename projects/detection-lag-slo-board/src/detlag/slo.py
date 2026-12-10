"""Per-customer SLO: 99.5% of minutes have every source reporting and detections under 5 minutes behind."""

from __future__ import annotations

from . import sim

LAG_LIMIT = 5.0
TARGET = 0.995
PAGE_BURN = 14.4


def bad(run: sim.Run, customer: str, minute: int) -> bool:
    return run.lag[customer][minute] > LAG_LIMIT or run.silent[customer][minute] > sim.SILENT_AFTER


def burn(run: sim.Run, customer: str, minute: int, window: int) -> float:
    start = max(0, minute - window + 1)
    count = sum(bad(run, customer, m) for m in range(start, minute + 1))
    return count / window / (1 - TARGET)


def paging(run: sim.Run, customer: str, minute: int) -> bool:
    return burn(run, customer, minute, 60) > PAGE_BURN and burn(run, customer, minute, 5) > PAGE_BURN


def opened_at(run: sim.Run) -> tuple[int, list[str]] | None:
    for minute in range(len(next(iter(run.lag.values())))):
        hit = [c for c in run.lag if paging(run, c, minute)]
        if hit:
            return minute, hit
    return None


def board(run: sim.Run, minute: int) -> list[dict]:
    return [{"customer": c, "lag": run.lag[c][minute], "silent": run.silent[c][minute], "unchecked": run.unchecked[c],
             "burn_1h": round(burn(run, c, minute, 60), 1), "burn_5m": round(burn(run, c, minute, 5), 1),
             "paging": paging(run, c, minute)} for c in run.lag]
