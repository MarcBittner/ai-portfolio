"""Run a candidate agent over the eval dataset, score it, and apply the regression gate."""

import hashlib
import json

from trace_eval.agents import BASELINE, run_agent
from trace_eval.judges import verdict
from trace_eval.scorers import SCORERS, score

MAX_SLICE_DROP = 0.05


def dataset_hash(cases: list[dict]) -> str:
    return hashlib.sha256(json.dumps(cases, sort_keys=True).encode()).hexdigest()[:16]


def evaluate(cases: list[dict], candidate: str, judge: str) -> dict:
    by_slice: dict[str, list[bool]] = {}
    scorer_hits = {n: 0 for n in SCORERS}
    results, lat, cost = [], 0, 0.0
    for c in cases:
        t = run_agent(candidate, c)
        sc = score(t, c)
        ok = verdict(judge, t, c)
        by_slice.setdefault(c["slice"], []).append(ok)
        for n, v in sc["scores"].items():
            scorer_hits[n] += v
        lat += t["latency_ms"]
        cost += t["cost_usd"]
        results.append(
            {
                "case_id": c["id"],
                "slice": c["slice"],
                "origin": c["origin"],
                "passed": ok,
                "failed": sc["failed"],
            }
        )
    n = len(cases)
    return {
        "candidate": candidate,
        "judge": judge,
        "dataset_hash": dataset_hash(cases),
        "n": n,
        "pass_rate": sum(r["passed"] for r in results) / n,
        "slices": {s: {"n": len(v), "pass_rate": sum(v) / len(v)} for s, v in sorted(by_slice.items())},
        "scorers": {k: v / n for k, v in scorer_hits.items()},
        "avg_latency_ms": round(lat / n),
        "avg_cost_usd": round(cost / n, 5),
        "results": results,
    }


def gate(report: dict, baseline: dict) -> dict:
    failing = []
    for s, b in baseline["slices"].items():
        cur = report["slices"].get(s, {"pass_rate": 0.0})["pass_rate"]
        if b["pass_rate"] - cur > MAX_SLICE_DROP:
            failing.append({"slice": s, "baseline": b["pass_rate"], "candidate": cur})
    overall_drop = baseline["pass_rate"] - report["pass_rate"] > MAX_SLICE_DROP
    reasons = [f"{f['slice']} fell from {f['baseline']:.0%} to {f['candidate']:.0%}" for f in failing]
    if overall_drop:
        reasons.append("overall pass rate fell")
    return {
        "passed": not reasons,
        "baseline": baseline["candidate"],
        "failing_slices": [f["slice"] for f in failing],
        "failing": failing,
        "reasons": reasons,
        "max_slice_drop": MAX_SLICE_DROP,
    }


def run_with_gate(cases: list[dict], candidate: str, judge: str) -> dict:
    report = evaluate(cases, candidate, judge)
    base = report if candidate == BASELINE else evaluate(cases, BASELINE, judge)
    report["gate"] = gate(report, base)
    report["baseline_pass_rate"] = base["pass_rate"]
    report["baseline_slices"] = base["slices"]
    return report
