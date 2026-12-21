from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from itertools import combinations

from .builds import Build

Step = tuple[str, Callable[[dict], None]]


def interleavings(a: list[Step], b: list[Step]) -> list[list[tuple[str, Step]]]:
    n = len(a) + len(b)
    out = []
    for pos in combinations(range(n), len(a)):
        ia, ib, seq = iter(a), iter(b), []
        for i in range(n):
            seq.append(("migrator", next(ia)) if i in pos else ("guest", next(ib)))
        out.append(seq)
    return out


def _fresh() -> dict:
    return {"src": "old", "dst": "stale", "dirty": True, "snap": False, "quiesced": False}


def _copy_if_snap(s: dict) -> None:
    if s["snap"]:
        s["dst"] = s["src"]


def _dirty_log_steps(clear_before_copy: bool) -> tuple[list[Step], list[Step]]:
    def snap(s):
        s["snap"] = s["dirty"]

    def clear(s):
        s["dirty"] = False

    def snap_and_clear(s):
        s["snap"] = s["dirty"]
        s["dirty"] = False

    if clear_before_copy:
        mig = [("get_and_clear_dirty_log", snap_and_clear), ("copy_page", _copy_if_snap)]
    else:
        mig = [("read_dirty_log", snap), ("copy_page", _copy_if_snap),
               ("clear_dirty_log", clear)]
    guest = [("guest_write_page", lambda s: s.__setitem__("src", "new")),
             ("mark_dirty", lambda s: s.__setitem__("dirty", True))]
    return mig, guest


def _dma_steps(quiesce: bool) -> tuple[list[Step], list[Step]]:
    def final_copy(s):
        if s["dirty"]:
            s["dst"] = s["src"]
            s["dirty"] = False

    def dma_write(s):
        if not s["quiesced"]:
            s["src"] = "new"

    def dma_mark(s):
        if not s["quiesced"] and s["src"] == "new":
            s["dirty"] = True

    mig = [("final_copy_dirty_pages", final_copy), ("save_device_state", lambda s: None)]
    if quiesce:
        mig.insert(0, ("quiesce_device", lambda s: s.__setitem__("quiesced", True)))
    return mig, [("device_dma_write", dma_write), ("iommu_mark_dirty", dma_mark)]


@dataclass(frozen=True)
class RaceCase:
    id: str
    title: str
    subsystem: str
    detail: str


CASES = [
    RaceCase("dirty-log-clear-order", "Dirty log cleared after the copy",
             "KVM dirty tracking",
             "A guest write that lands between the page copy and the log clear loses its dirty "
             "bit. The destination keeps the stale page and nothing ever re-sends it."),
    RaceCase("dma-after-final-copy", "Device DMA after the final copy",
             "VFIO and IOMMU dirty tracking",
             "A passthrough device keeps writing memory after the last dirty round because it "
             "was not quiesced first. The destination resumes on stale memory."),
]
CASE_BY_ID = {c.id: c for c in CASES}


def _steps_for(case_id: str, b: Build):
    if case_id == "dirty-log-clear-order":
        return _dirty_log_steps(b.clear_before_copy)
    return _dma_steps(b.quiesce_before_final)


def explore(case_id: str, b: Build) -> dict:
    mig, guest = _steps_for(case_id, b)
    schedules = interleavings(mig, guest)
    failing = []
    for sched in schedules:
        s = _fresh()
        trace = []
        for who, (name, fn) in sched:
            fn(s)
            trace.append({"actor": who, "step": name, "src": s["src"], "dst": s["dst"],
                          "dirty": s["dirty"]})
        if case_id == "dirty-log-clear-order" and s["dirty"]:  # a later pre-copy round re-sends
            s["dst"] = s["src"]
        if s["dst"] != s["src"]:
            failing.append({"order": [f"{who}:{name}" for who, (name, _) in sched],
                            "trace": trace, "final": {"src": s["src"], "dst": s["dst"]}})
    return {"case": case_id, "build": b.id, "schedules": len(schedules),
            "failing": len(failing),
            "reproducer": min(failing, key=lambda f: len(f["order"])) if failing else None}


def matrix(builds: list[Build]) -> list[dict]:
    rows = []
    for b in builds:
        cells = {c.id: explore(c.id, b) for c in CASES}
        rows.append({"build": b.id, "label": b.label,
                     "cells": {k: {"schedules": v["schedules"], "failing": v["failing"]}
                               for k, v in cells.items()},
                     "pass": all(v["failing"] == 0 for v in cells.values())})
    return rows
