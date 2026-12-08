from __future__ import annotations

import json
import time
from pathlib import Path

from . import registry
from .clusters import clusters
from .data import SCENARIOS, base_cases, make_case
from .extract import VERSIONS
from .gate import gate
from .judge import calibration
from .metrics import evaluate, summary

STORED = Path(__file__).resolve().parents[2] / "eval" / "stored-report.json"


def cases(include_added: bool = True) -> list[dict]:
    return base_cases() + (registry.added_cases() if include_added else [])


def report(version: str, include_added: bool = True) -> dict:
    t0 = time.perf_counter()
    rep = evaluate(cases(include_added), version)
    rep["ms"] = round((time.perf_counter() - t0) * 1000, 1)
    return rep


def run_gate(candidate: str, baseline: str | None = None, include_added: bool = True) -> dict:
    base = baseline or registry.production()
    return gate(evaluate(cases(include_added), candidate), evaluate(cases(include_added), base))


def promote(candidate: str) -> dict:
    g = run_gate(candidate)
    if g["pass"]:
        registry.set_production(candidate)
    registry.record(candidate, "promote", {"pass": g["pass"], "failing_slices": g["failing_slices"]})
    return {**g, "promoted": g["pass"], "production": registry.production()}


def add_cluster_case(version: str, cluster_id: str) -> dict:
    cl = next((c for c in clusters(report(version)) if c["id"] == cluster_id), None)
    if cl is None:
        raise KeyError(cluster_id)
    rep_case = next(c for c in cases() if c["id"] == cl["cases"][0])
    scenario = rep_case["scenario"]
    param = 100 + list(SCENARIOS).index(scenario)
    return registry.add_case(cluster_id, {**make_case(scenario, param), "cluster": cluster_id})


def stored_check() -> dict:
    ref = json.loads(STORED.read_text())
    return {"matches": stored_report() == ref, "versions": sorted(ref["versions"])}


def stored_report() -> dict:
    base = base_cases()
    reps = {v: evaluate(base, v) for v in VERSIONS}
    prod = reps["v2"]
    return {
        "judge": {k: v for k, v in calibration().items() if k != "disagreements"},
        "versions": {v: summary(r) for v, r in reps.items()},
        "gates_vs_v2": {v: {k: g[k] for k in ("pass", "failing_slices", "deltas")}
                        for v in VERSIONS if v != "v2" for g in [gate(reps[v], prod)]},
    }
