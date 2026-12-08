"""Per-slice metrics, judge calibration, failure clusters, regression gate, POC criteria."""

from __future__ import annotations

import math
from collections import defaultdict

from .judge import LATENCY_BUDGET_MS, evaluate_trace

MAX_SLICE_DROP = 0.05
MIN_KAPPA = 0.60
MAX_HALLUC_RATE = 0.08
MIN_TOOL_ACC = 0.92
MAX_P95_GROWTH = 0.25
MAX_COST_GROWTH = 0.30
MIN_TRACES = 60
MIN_SLICES = 4

MODE_TEXT = {
    "ungrounded_figure": "Answer states a figure that no tool result contains",
    "ungrounded_action": "Answer claims an action no tool call performed",
    "wrong_tool": "Called the wrong tool",
    "skipped_lookup": "Acted without looking the order up first",
    "wrong_order_id": "Tool call used a different order id than the customer's",
    "forbidden_update": "Changed an order that policy says is locked",
    "slow": f"Slower than the {LATENCY_BUDGET_MS} ms budget",
    "judge_missed": "Humans flagged it, the judge did not (blind spot)",
}


def percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    s = sorted(values)
    k = max(0, math.ceil(p / 100 * len(s)) - 1)
    return float(s[k])


def kappa(pairs: list[tuple[bool, bool]]) -> float | None:
    n = len(pairs)
    if not n:
        return None
    a = sum(1 for x, y in pairs if x == y) / n
    pj = sum(1 for x, _ in pairs if x) / n
    ph = sum(1 for _, y in pairs if y) / n
    pe = pj * ph + (1 - pj) * (1 - ph)
    return 1.0 if pe == 1 else (a - pe) / (1 - pe)


def _rate(num: int, den: int) -> float:
    return round(num / den, 4) if den else 0.0


def calibration(traces: list[dict], evals: list[dict]) -> dict:
    pairs = [(e["judge"]["flag"], t["human"]["hallucinated"])
             for t, e in zip(traces, evals, strict=True) if t.get("human")]
    if not pairs:
        return {"n": 0, "kappa": None, "agreement": None, "matrix": None}
    tp = sum(1 for j, h in pairs if j and h)
    fp = sum(1 for j, h in pairs if j and not h)
    fn = sum(1 for j, h in pairs if not j and h)
    tn = sum(1 for j, h in pairs if not j and not h)
    k = kappa(pairs)
    return {"n": len(pairs), "kappa": round(k, 3), "agreement": _rate(tp + tn, len(pairs)),
            "matrix": {"tp": tp, "fp": fp, "fn": fn, "tn": tn}}


def run_eval(traces: list[dict]) -> dict:
    evals = [evaluate_trace(t) for t in traces]
    by_slice: dict[str, list[int]] = defaultdict(list)
    for i, t in enumerate(traces):
        by_slice[t["slice"]].append(i)

    def block(idx: list[int]) -> dict:
        n = len(idx)
        ts = [traces[i] for i in idx]
        es = [evals[i] for i in idx]
        tooled = [e for e in es if e["tools"]["ok"] is not None]
        lat = [t["total_ms"] for t in ts]
        return {
            "n": n,
            "pass_rate": _rate(sum(e["passed"] for e in es), n),
            "hallucination_rate": _rate(sum(e["judge"]["flag"] for e in es), n),
            "tool_accuracy": _rate(sum(e["tools"]["ok"] for e in tooled), len(tooled)) if tooled else None,
            "slow": sum(e["slow"] for e in es),
            "p50_ms": round(percentile(lat, 50)),
            "p95_ms": round(percentile(lat, 95)),
            "cost_per_1k_usd": round(1000 * math.fsum(t["cost_usd"] for t in ts) / n, 3) if n else 0.0,
            "tokens_per_trace": round(sum(t["tokens_in"] + t["tokens_out"] for t in ts) / n) if n else 0,
        }

    return {
        "overall": block(list(range(len(traces)))),
        "slices": {s: block(ix) for s, ix in by_slice.items()},
        "calibration": calibration(traces, evals),
        "evals": evals,
    }


def gate(base: dict, cand: dict, cal: dict | None = None) -> dict:
    reasons = []
    for sl, b in base["slices"].items():
        c = cand["slices"].get(sl)
        if c and b["pass_rate"] - c["pass_rate"] > MAX_SLICE_DROP + 1e-9:
            reasons.append({"kind": "slice_regression", "slice": sl, "baseline": b["pass_rate"],
                            "candidate": c["pass_rate"], "delta": round(c["pass_rate"] - b["pass_rate"], 4)})
    bp, cp = base["overall"]["p95_ms"], cand["overall"]["p95_ms"]
    if bp and cp / bp - 1 > MAX_P95_GROWTH:
        reasons.append({"kind": "latency", "slice": None, "baseline": bp, "candidate": cp,
                        "delta": round(cp / bp - 1, 4)})
    cal = cal or cand["calibration"]
    if cal.get("kappa") is not None and cal["kappa"] < MIN_KAPPA:
        reasons.append({"kind": "judge_untrusted", "slice": None, "baseline": MIN_KAPPA,
                        "candidate": cal["kappa"], "delta": round(cal["kappa"] - MIN_KAPPA, 3)})
    return {"decision": "block" if reasons else "pass", "reasons": reasons,
            "rule": f"block when a slice pass rate drops by more than {int(MAX_SLICE_DROP * 100)} points, "
                    f"overall p95 grows more than {int(MAX_P95_GROWTH * 100)}%, or judge kappa is below {MIN_KAPPA}"}


def clusters(traces: list[dict], evals: list[dict]) -> list[dict]:
    groups: dict[str, list[dict]] = defaultdict(list)
    for t, e in zip(traces, evals, strict=True):
        for m in dict.fromkeys(e["modes"]):
            groups[m].append({"trace_id": t["trace_id"], "slice": t["slice"], "question": t["question"]})
    out = []
    for m, items in groups.items():
        sl: dict[str, int] = defaultdict(int)
        for it in items:
            sl[it["slice"]] += 1
        out.append({"mode": m, "title": MODE_TEXT.get(m, m), "count": len(items), "slices": dict(sl),
                    "examples": items})
    return sorted(out, key=lambda c: (-c["count"], c["mode"]))


def criteria(base: dict, cand: dict, cal: dict, g: dict) -> list[dict]:
    o, b = cand["overall"], base["overall"]
    cost_growth = (o["cost_per_1k_usd"] / b["cost_per_1k_usd"] - 1) if b["cost_per_1k_usd"] else 0.0
    regress = [r["slice"] for r in g["reasons"] if r["kind"] == "slice_regression"]
    rows = [
        ("Coverage", f"at least {MIN_TRACES} traces across {MIN_SLICES} slices",
         f"{o['n']} traces, {len(cand['slices'])} slices", o["n"] >= MIN_TRACES and len(cand["slices"]) >= MIN_SLICES),
        ("Judge agrees with human labels", f"Cohen's kappa at least {MIN_KAPPA}",
         f"kappa {cal['kappa']}", cal["kappa"] is not None and cal["kappa"] >= MIN_KAPPA),
        ("Hallucination rate", f"at most {int(MAX_HALLUC_RATE * 100)}% of traces",
         f"{o['hallucination_rate'] * 100:.1f}%", o["hallucination_rate"] <= MAX_HALLUC_RATE),
        ("Tool-use accuracy", f"at least {int(MIN_TOOL_ACC * 100)}% of traces",
         f"{(o['tool_accuracy'] or 0) * 100:.1f}%", (o["tool_accuracy"] or 0) >= MIN_TOOL_ACC),
        ("p95 latency", f"at most {LATENCY_BUDGET_MS} ms", f"{o['p95_ms']} ms", o["p95_ms"] <= LATENCY_BUDGET_MS),
        ("Cost per 1k traces", f"at most {int(MAX_COST_GROWTH * 100)}% above baseline",
         f"{cost_growth * 100:+.1f}% vs baseline", cost_growth <= MAX_COST_GROWTH),
        ("No slice regression", f"no slice drops more than {int(MAX_SLICE_DROP * 100)} points vs baseline",
         ", ".join(regress) if regress else "none", not regress),
    ]
    return [{"criterion": c, "target": t, "measured": m, "met": bool(ok)} for c, t, m, ok in rows]


def sheet_markdown(candidate: str, rows: list[dict], decision: str, narrative: str) -> str:
    lines = [f"# POC success criteria: candidate {candidate} vs baseline v1", "",
             f"**Decision: {'PROCEED' if all(r['met'] for r in rows) else 'DO NOT PROMOTE YET'}** "
             f"(regression gate: {decision})", "", narrative, "",
             "| Criterion | Target | Measured | Result |", "|---|---|---|---|"]
    for r in rows:
        lines.append(f"| {r['criterion']} | {r['target']} | {r['measured']} | {'met' if r['met'] else 'NOT MET'} |")
    return "\n".join(lines) + "\n"
