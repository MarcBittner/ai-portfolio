"""Roll runs up per step, then gate a candidate against the shipped version step by step."""

import math
from functools import cache

from .data import QUESTIONS
from .pipeline import STEPS, VERSIONS, run

BASELINE = "v1-prod"
MAX_PASS_DROP = 5.0  # points
MAX_P95_RISE = 0.20
MAX_COST_RISE = 0.20


def percentile(values: list[float], p: float) -> float:
    s = sorted(values)
    return s[max(0, math.ceil(p / 100 * len(s)) - 1)]


@cache
def runs(version: str) -> tuple:
    return tuple(run(VERSIONS[version], q) for q in QUESTIONS)


def scorecard(version: str) -> dict:
    rs = runs(version)
    n = len(rs)
    rows = []
    for i, name in enumerate(STEPS):
        spans = [r["spans"][i] for r in rs]
        rows.append(
            {
                "step": name,
                "pass_pct": round(100 * sum(s["passed"] for s in spans) / n, 1),
                "failed": sum(not s["passed"] for s in spans),
                "first_failures": sum(r["first_failed_step"] == name for r in rs),
                "p50_ms": percentile([s["ms"] for s in spans], 50),
                "p95_ms": percentile([s["ms"] for s in spans], 95),
                "cost_per_1k_usd": round(1000 * math.fsum(s["cost_usd"] for s in spans) / n, 3),
            }
        )
    slices = {}
    for r in rs:
        ok, total = slices.get(r["slice"], (0, 0))
        slices[r["slice"]] = (ok + r["passed"], total + 1)
    return {
        "version": version,
        "note": VERSIONS[version].note,
        "questions": n,
        "end_to_end_pass_pct": round(100 * sum(r["passed"] for r in rs) / n, 1),
        "p95_ms": percentile([r["ms"] for r in rs], 95),
        "cost_per_1k_usd": round(1000 * math.fsum(r["cost_usd"] for r in rs) / n, 3),
        "steps": rows,
        "slices": {k: round(100 * ok / total, 1) for k, (ok, total) in sorted(slices.items())},
        "runs": [
            {k: r[k] for k in ("id", "slice", "question", "passed", "first_failed_step", "ms", "cost_usd")}
            for r in rs
        ],
    }


def gate(candidate: str, baseline: str = BASELINE) -> dict:
    base, cand = scorecard(baseline), scorecard(candidate)
    reasons = []
    for b, c in zip(base["steps"], cand["steps"], strict=True):
        if b["pass_pct"] - c["pass_pct"] > MAX_PASS_DROP:
            reasons.append(f"{c['step']}: pass rate fell from {b['pass_pct']}% to {c['pass_pct']}%")
    if cand["p95_ms"] > base["p95_ms"] * (1 + MAX_P95_RISE):
        reasons.append(f"end-to-end p95 rose from {base['p95_ms']} ms to {cand['p95_ms']} ms")
    if cand["cost_per_1k_usd"] > base["cost_per_1k_usd"] * (1 + MAX_COST_RISE):
        reasons.append(
            f"cost per 1,000 runs rose from ${base['cost_per_1k_usd']} to ${cand['cost_per_1k_usd']}"
        )
    return {
        "candidate": candidate,
        "baseline": baseline,
        "decision": "block" if reasons else "ship",
        "reasons": reasons,
        "base": base,
        "cand": cand,
    }


def prometheus() -> str:
    out = [
        "# TYPE rag_step_pass_ratio gauge",
        "# TYPE rag_step_latency_p95_seconds gauge",
        "# TYPE rag_step_cost_usd_per_1k_runs gauge",
    ]
    for v in VERSIONS:
        for s in scorecard(v)["steps"]:
            labels = f'{{version="{v}",step="{s["step"]}"}}'
            out.append(f"rag_step_pass_ratio{labels} {s['pass_pct'] / 100:.4f}")
            out.append(f"rag_step_latency_p95_seconds{labels} {s['p95_ms'] / 1000:.3f}")
            out.append(f"rag_step_cost_usd_per_1k_runs{labels} {s['cost_per_1k_usd']}")
    return "\n".join(out) + "\n"
