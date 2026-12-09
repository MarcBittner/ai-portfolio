"""One run: map, gate, reconcile twice, report, record."""

from __future__ import annotations

import csv
import hashlib
import io
import itertools
import threading
import time
from collections import Counter
from datetime import UTC, datetime

import numpy as np

from . import engines, mapping, samples

MAX_ROWS = 20_000
# Below this share of ids found on both sides, the two files are not the same population.
MIN_OVERLAP = 0.8
# One field disagreeing on most matched rows means a mapping or unit fault, not real breaks.
MAX_FIELD_BREAK_RATE = 0.5


class BadInput(ValueError):
    pass


def read_csv(text: str, name: str) -> tuple[list[str], list[dict]]:
    reader = csv.DictReader(io.StringIO(text.lstrip("﻿").strip()))
    header = reader.fieldnames or []
    rows = [{h: (r.get(h) or "") for h in header} for r in itertools.islice(reader, MAX_ROWS + 1)]
    if len(header) < 2 or not rows:
        raise BadInput(f"{name}: need a header row and at least one data row")
    if len(rows) > MAX_ROWS:
        raise BadInput(f"{name}: more than {MAX_ROWS} rows")
    if len(set(header)) != len(header):
        raise BadInput(f"{name}: duplicate column names")
    return header, rows


class Registry:
    """Run history, in memory: the demo host has a read-only filesystem."""

    def __init__(self, keep: int = 50):
        self.runs: list[dict] = []
        self.keep = keep
        self._next = itertools.count(1)
        self._lock = threading.Lock()

    def add(self, run: dict) -> dict:
        with self._lock:
            run["id"] = next(self._next)
            self.runs = (self.runs + [run])[-self.keep:]
        return run


def _timed(fn, a, b) -> tuple[list, float]:
    t = time.perf_counter()
    out = fn(a, b)
    return out, round((time.perf_counter() - t) * 1000, 1)


def run(blotter_csv: str, broker_csv: str, use_model: bool = False, visitor: str = "",
        job: str = "adhoc") -> dict:
    started = time.perf_counter()
    inputs, maps, tables, failures = {}, {}, {}, []
    for name, text in (("blotter", blotter_csv), ("broker", broker_csv)):
        header, rows = read_csv(text, name)
        inputs[name] = {"rows": len(rows), "columns": header,
                        "sha256": hashlib.sha256(text.encode()).hexdigest()[:12]}
        # The blotter is our own system of record with a known header; only the
        # outside export needs a model.
        proposal = mapping.propose(header, rows, use_model and name == "broker", visitor)
        maps[name] = proposal
        bad = [c for c in proposal["checks"] if not c["ok"]]
        failures += [f"{name}.{c['field']}: {c['why']}"
                     + (f" (for example {c['bad_example'][:40]!r})" if c["bad_example"] else "")
                     for c in bad]
        if not bad:
            tables[name] = engines.clean(rows, proposal["mapping"])
            inputs[name]["dropped_rows"] = len(rows) - len(tables[name]["trade_id"])

    report = {"job": job, "at": datetime.now(UTC).isoformat(timespec="seconds"),
              "inputs": inputs, "mappings": maps, "failures": failures, "breaks": [],
              "counts": {}, "parity": None, "timings_ms": {}, "stats": {}}
    if not failures:
        a, b = tables["blotter"], tables["broker"]
        pd_breaks, pd_ms = _timed(engines.with_pandas, a, b)
        pl_breaks, pl_ms = _timed(engines.with_polars, a, b)
        report["timings_ms"] = {"pandas": pd_ms, "polars": pl_ms}
        report["parity"] = pd_breaks == pl_breaks
        if not report["parity"]:
            failures.append("pandas and Polars disagree: result withheld")
        counts = Counter(k for _, k, _, _ in pd_breaks)
        ids_a, ids_b = set(a["trade_id"]), set(b["trade_id"])
        matched = len(ids_a & ids_b)
        overlap = matched / max(len(ids_a | ids_b), 1)
        if overlap < MIN_OVERLAP:
            failures.append(f"only {overlap:.0%} of trade ids appear in both files")
        failures += [f"{f} disagrees on {counts[f] / matched:.0%} of matched trades: "
                     "likely a changed unit or meaning"
                     for f in engines.COMPARED
                     if matched and counts[f] / matched > MAX_FIELD_BREAK_RATE]
        report["counts"] = dict(sorted(counts.items()))
        gaps = np.array([abs(float(x) - float(y)) for _, k, x, y in pd_breaks if k == "price"])
        report["stats"] = {
            "matched": matched, "overlap": round(overlap, 4), "breaks": len(pd_breaks),
            "median_price_gap": round(float(np.median(gaps)), 2) if gaps.size else 0.0,
        }
        report["breaks"] = [{"trade_id": t, "kind": k, "blotter": x, "broker": y}
                            for t, k, x, y in pd_breaks]
    report["status"] = "blocked" if failures else ("breaks" if report["breaks"] else "clean")
    report["duration_ms"] = round((time.perf_counter() - started) * 1000, 1)
    return report


SAMPLES = {
    "sample": {"title": "Messy broker export", "seed": 7, "drift": False},
    "drift": {"title": "Same export after the broker changed its format", "seed": 7,
              "drift": True},
}


def sample_inputs(name: str) -> dict:
    s = SAMPLES[name]
    return samples.make(seed=s["seed"], drift=s["drift"])


def benchmark(n: int = 100_000) -> dict:
    data = samples.make(seed=11, n=n)
    tables = {}
    for name in ("blotter", "broker"):
        reader = csv.DictReader(io.StringIO(data[name]))
        rows = list(reader)
        m = mapping.heuristic(reader.fieldnames, rows[:200])
        tables[name] = engines.clean(rows, m)
    a, pd_ms = _timed(engines.with_pandas, tables["blotter"], tables["broker"])
    b, pl_ms = _timed(engines.with_polars, tables["blotter"], tables["broker"])
    return {"rows": n, "pandas_ms": pd_ms, "polars_ms": pl_ms, "identical": a == b,
            "breaks": len(a)}
