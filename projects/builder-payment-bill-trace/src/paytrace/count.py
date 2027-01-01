"""The 40 made-up requests, run through the tool and through the usual worksheet."""

import copy
import sqlite3
import tempfile
import time
from datetime import date, timedelta
from pathlib import Path

from . import db, gen, reader, worksheet
from .checks import check, split

__all__ = ["run", "run_case", "split"]


def readings_of(case: dict) -> dict:
    return {p["id"]: reader.read(p["kind"], p["text"]) for p in case["papers"]}


def _with_history(case: dict) -> dict:
    """The paid bill's paper was read when it was paid; that reading is what lets both bills be marked."""
    paid = []
    for entry in case["paid"]:
        if "paper" in entry:
            entry = {**entry, "reading": reader.read("bill", entry["paper"]["text"]).fields}
        paid.append(entry)
    return {**case, "paid": paid}


def run_case(case: dict, readings: dict | None = None) -> dict:
    from .flow import sentence

    readings = readings or readings_of(case)
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "case.sqlite"
        conn = db.create(path)
        db.seed(conn, _with_history(case))
        conn.close()
        reading = db.open_reader(path)
        try:
            result = check(reading, "here", readings)
        finally:
            reading.close()
    result["sentence"] = sentence(result)
    return result


def _bound(found: int, planted: int) -> int:
    """The share of faults, in percent, that could still slip through: the upper end of the exact 95 percent
    range for `planted - found` misses in `planted` tries (one-sided)."""
    misses = planted - found
    if misses == planted:
        return 100
    low, high = misses / planted, 1.0
    for _ in range(60):
        p = (low + high) / 2
        tail, term = 0.0, (1 - p) ** planted
        for k in range(misses + 1):
            tail += term
            term *= (planted - k) / (k + 1) * p / (1 - p)
        low, high = (p, high) if tail > 0.05 else (low, p)
    return round(high * 100)


def probe() -> dict:
    """A fault outside the eight planted kinds: the paid bill sent again with its last day of work moved by a day."""
    case = next(c for c in gen.cases() if c["answer"]["fault"] == "sent_twice")
    line = case["answer"]["line"]
    readings = readings_of(case)
    fields = copy.deepcopy(readings[f"bill-{line}"].fields)
    fields["work_to"]["value"] = (date.fromisoformat(fields["work_to"]["value"]) - timedelta(days=1)).isoformat()
    readings[f"bill-{line}"] = reader.Reading(fields, 1)
    row = next(r for r in run_case(case, readings)["lines"] if r["line"] == line)
    return {"line": line, "verdict": row["verdict"]}


def run() -> dict:
    cases = gen.cases()
    readings = [readings_of(c) for c in cases]
    start = time.perf_counter()
    results = [run_case(c, r) for c, r in zip(cases, readings)]
    seconds = time.perf_counter() - start

    rows = {"tool": {"found": 0, "held_for_nothing": 0, "papers": 0},
            "worksheet": {"found": 0, "held_for_nothing": 0, "papers": 0}}
    misses, needless, by_kind, held_requests = [], [], {}, 0
    for case, read, result in zip(cases, readings, results):
        fault, at = case["answer"]["fault"], case["answer"]["line"]
        held = [r for r in result["lines"] if r["verdict"] == "hold"]
        stopped = worksheet.flags(case, read)
        held_requests += bool(held)
        papers = set(result["unread"]) | {pid for r in held for pid in r["bills"]}
        rows["tool"]["papers"] += len(papers)
        rows["worksheet"]["papers"] += len(case["papers"])
        wrong = [r for r in held if r["line"] != at]
        if fault:
            found = any(r["line"] == at for r in held)
            rows["tool"]["found"] += found
            rows["worksheet"]["found"] += stopped
            kind = by_kind.setdefault(fault, {"planted": 0, "tool": 0, "worksheet": 0})
            kind["planted"] += 1
            kind["tool"] += found
            kind["worksheet"] += stopped
            if not found:
                misses.append({"id": case["id"], "fault": fault, "line": at})
        else:
            rows["tool"]["held_for_nothing"] += bool(wrong)
            rows["worksheet"]["held_for_nothing"] += stopped
        needless += [{"id": case["id"], "line": r["line"], "why": r["reasons"][0]["text"]} for r in wrong]
    planted = sum(1 for c in cases if c["answer"]["fault"])
    read_all = [r for each in readings for r in each.values()]
    return {
        "seed": gen.SEED, "requests": len(cases), "papers": len(read_all), "faulted": planted,
        "right": len(cases) - planted, "rows": rows, "by_kind": by_kind, "misses": misses, "needless": needless,
        "could_slip": _bound(rows["tool"]["found"], planted), "held_requests": held_requests,
        "read_twice": sum(r.attempts > 1 for r in read_all), "unread": sum(r.fields is None for r in read_all),
        "check_seconds": round(seconds, 3), "reading_seconds": round(sum(r.seconds for r in read_all), 1),
        "outside": probe(), "sqlite": sqlite3.sqlite_version,
    }
