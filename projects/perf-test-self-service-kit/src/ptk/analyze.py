"""Deterministic run analysis. The model never decides a verdict."""
from __future__ import annotations

import math
import re
import statistics
from typing import Any


def robust(values: list[float]) -> tuple[float, float]:
    med = statistics.median(values)
    mad = statistics.median(abs(v - med) for v in values) * 1.4826
    return med, max(mad, 0.005 * med)


def knee(ramp: list[dict[str, float]]) -> dict[str, float] | None:
    """Last ramp step whose p95 is still within 1.5x of the first step; None when the ramp never degrades."""
    first = ramp[0]["p95_ms"]
    for i, step in enumerate(ramp):
        if step["p95_ms"] > 1.5 * first:
            return ramp[i - 1] if i else None
    return None


def analyze(run: dict[str, Any]) -> dict[str, Any]:
    cand, thr = run["candidate"], run["thresholds"]
    med, scale = robust([b["p95_ms"] for b in run["baseline"]])
    delta = cand["p95_ms"] / med - 1
    z = (cand["p95_ms"] - med) / scale
    cv = scale / med
    err_med, _ = robust([b["err_pct"] for b in run["baseline"]])
    k = knee(run["ramp"])
    target = run["target_rps"]
    headroom = round(k["rps"] / target, 2) if k else None
    checks = [
        {"name": "p95 under threshold", "ok": cand["p95_ms"] <= thr["p95_ms"], "observed": cand["p95_ms"], "limit": thr["p95_ms"]},
        {"name": "error rate under threshold", "ok": cand["err_pct"] <= thr["err_pct"], "observed": cand["err_pct"], "limit": thr["err_pct"]},
    ]
    threshold_only = "pass" if all(c["ok"] for c in checks) else "fail"
    reasons: list[str] = []
    if not checks[0]["ok"]:
        verdict, reasons = "fail", [f"p95 {cand['p95_ms']} ms is over the {thr['p95_ms']} ms threshold"]
    elif not checks[1]["ok"]:
        verdict, reasons = "fail", [f"error rate {cand['err_pct']}% is over the {thr['err_pct']}% threshold"]
    elif delta >= 0.15 and z >= 3:
        verdict = "fail"
        reasons = [f"p95 is {delta:.0%} above the baseline median {med:.1f} ms, {z:.1f} robust deviations out, though under the threshold"]
    elif delta >= 0.05 and z < 3:
        verdict = "inconclusive"
        reasons = [f"p95 is {delta:.0%} above the baseline median but only {z:.1f} robust deviations out (baseline spread {cv:.0%}); rerun 3 times before deciding"]
    elif delta >= 0.05:
        verdict, reasons = "warn", [f"p95 is {delta:.0%} above the baseline median, {z:.1f} robust deviations out"]
    elif headroom is not None and headroom < 1.25:
        verdict = "warn"
        reasons = [f"p95 is fine at {target} rps but latency degrades beyond {k['rps']} rps: headroom is {headroom}x the target"]  # type: ignore[index]
    else:
        verdict, reasons = "pass", ["within thresholds and within the baseline spread"]
    return {"verdict": verdict, "threshold_only_verdict": threshold_only, "reasons": reasons, "checks": checks,
            "baseline_median_p95_ms": round(med, 1), "baseline_spread_pct": round(cv * 100, 1), "delta_pct": round(delta * 100, 1),
            "robust_z": round(z, 1), "baseline_err_pct": round(err_med, 3), "knee": k, "headroom": headroom}


def facts_line(run: dict[str, Any], res: dict[str, Any]) -> str:
    c = run["candidate"]
    return (f"{run['service']} {run['endpoint']}: verdict {res['verdict']}. p95 {c['p95_ms']} ms versus baseline {res['baseline_median_p95_ms']} ms "
            f"({res['delta_pct']}%), error rate {c['err_pct']}%. {res['reasons'][0]}.")


def numbers(text: str) -> set[str]:
    return {m.rstrip(".") for m in re.findall(r"\d+(?:\.\d+)?", text)}


def note(run: dict[str, Any], res: dict[str, Any]) -> str:
    c = run["candidate"]
    lines = [f"Performance evidence for {run['service']} ({run['endpoint']}), run {c['run']}: **{res['verdict'].upper()}**", "",
             f"- p95 {c['p95_ms']} ms (baseline median {res['baseline_median_p95_ms']} ms, {res['delta_pct']:+}%)",
             f"- error rate {c['err_pct']}% (limit {run['thresholds']['err_pct']}%)",
             f"- {res['reasons'][0]}"]
    if res["threshold_only_verdict"] != res["verdict"] and res["verdict"] in ("fail", "warn"):
        lines.append("- a threshold-only check would have said PASS")
    return "\n".join(lines)


def spark(values: list[float]) -> str:
    lo, hi = min(values), max(values)
    return "".join("▁▂▃▄▅▆▇█"[0 if hi == lo else min(7, math.floor((v - lo) / (hi - lo) * 8))] for v in values)
