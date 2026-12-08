"""Cutover plan: waves chosen by code from the scan, dates that skip the Open Enrollment freeze,
and a peak-load check against the legacy tier."""

from __future__ import annotations

from datetime import date, timedelta

from strangler import cfml
from strangler.samples import MODULES

FREEZE_START, FREEZE_END = (11, 1), (1, 15)
SPACING_DAYS = 14


def in_freeze(d: date) -> bool:
    md = (d.month, d.day)
    return md >= FREEZE_START or md <= FREEZE_END


def next_cutover(d: date) -> date:
    while in_freeze(d) or d.weekday() >= 4:
        d += timedelta(days=1)
    return d


def wave_of(scan: dict) -> tuple[int, str]:
    kinds = {f["kind"] for f in scan["findings"]}
    if "PCI" in scan["classes"]:
        return 3, "Card scope reduction: tokenize at the processor, then port without card columns"
    if "stored-proc" in kinds:
        return 4, "Rewrite by hand after reading the stored procedure; shadow-read before cutover"
    if "PHI" in scan["classes"]:
        return 2, "Shadow reads against Postgres, field-level access checks, then cut over"
    return 1, "Port first: no regulated data, carries peak traffic"


def capacity(peak_rps: float, nodes: int, per_node: float) -> dict:
    cap = nodes * per_node
    util = peak_rps / cap if cap else float("inf")
    return {"peak_rps": round(peak_rps, 1), "capacity_rps": cap, "utilisation": round(util, 2),
            "status": "page" if util > 0.85 else "warn" if util > 0.7 else "ok"}


def build(multiple: float = 6, nodes: int = 6, per_node: float = 40, start: date | None = None) -> dict:
    start = start or date(2026, 12, 8)
    rows = []
    for name, m in MODULES.items():
        scan = cfml.scan(m["source"])
        wave, why = wave_of(scan)
        rows.append({"module": name, "title": m["title"], "baseline_rps": m["baseline_rps"],
                     "peak_rps": m["baseline_rps"] * multiple, "classes": scan["classes"],
                     "hotfix": [f["id"] for f in scan["findings"] if f["severity"] == "high"],
                     "complexity": scan["complexity"], "wave": wave, "why": why})
    rows.sort(key=lambda r: (r["wave"], -r["peak_rps"], r["complexity"]))
    day = start
    remaining = sum(r["peak_rps"] for r in rows)
    for i, r in enumerate(rows, 1):
        naive = day + timedelta(days=SPACING_DAYS if i > 1 else 0)
        day = next_cutover(naive)
        r["id"] = f"W{i}"
        r["cutover"] = day.isoformat()
        r["slipped"] = (day - naive).days > 3
        remaining -= r["peak_rps"]
        r["legacy_peak_after"] = round(remaining, 1)
    total_peak = sum(r["peak_rps"] for r in rows)
    return {"multiple": multiple, "start": start.isoformat(), "waves": rows,
            "before": capacity(total_peak, nodes, per_node),
            "freeze": "No cutover from 1 Nov to 15 Jan or on Fridays and weekends",
            "hotfixes": [{"module": r["module"], "findings": r["hotfix"]} for r in rows if r["hotfix"]],
            "alerts": [
                {"name": "legacy tier utilisation", "page_above": 0.85, "warn_above": 0.7},
                {"name": "p95 latency per migrated route", "page_above_ms": 800},
                {"name": "shadow-read mismatch rate", "page_above": 0.001}]}
