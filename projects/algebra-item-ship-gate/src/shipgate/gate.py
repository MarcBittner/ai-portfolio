"""Benchmark a candidate on a fixed item set and decide ship or hold."""
from __future__ import annotations

import time

from . import wording
from .items import SKILLS, generate, verify

CANDIDATES = {
    "v1-templates": {"generator": "v1", "model": False, "about": "First prototype: rules only, plain equations"},
    "v2-templates": {"generator": "v2", "model": False, "about": "Fixed rules, plain equations"},
    "v2-model-wording": {"generator": "v2", "model": True, "about": "Fixed rules plus a language model that writes the story problem"},
}
THRESHOLDS = {"quality_min": 0.99, "reliability_min": 0.95, "latency_p95_ms_max": 2000.0, "cost_per_1k_usd_max": 0.05}
# Assumed list price for a small hosted model, used to turn measured tokens into cost.
USD_PER_1K_TOKENS = 0.0006


def p95(values: list[float]) -> float:
    s = sorted(values)
    return s[max(0, -(-95 * len(s) // 100) - 1)]


def run(name: str, items_per_skill: int = 30, model_items: int = 4, complete=wording.gateway) -> dict:
    cand = CANDIDATES[name]
    failures: list[dict] = []
    latencies: list[float] = []
    total = passed = 0
    for skill in SKILLS:
        for seed in range(items_per_skill):
            t0 = time.perf_counter()
            item = generate(cand["generator"], skill, seed)
            problems = verify(item)
            latencies.append((time.perf_counter() - t0) * 1000)
            total += 1
            passed += not problems
            if problems and len(failures) < 6:
                failures.append({"equation": item.equation, "key": item.key, "choices": item.choices, "problems": problems})
    served, tokens, model_latency, samples = 1.0, 0, [], []
    if cand["model"]:
        ok = 0
        for seed, skill in zip(range(model_items), list(SKILLS) * model_items, strict=False):
            result = wording.write(generate("v2", skill, seed), complete)
            ok += result["source"] == "model"
            tokens += result["tokens"]
            model_latency.append(result["ms"])
            samples.append(result)
        served = ok / model_items
    metrics = {
        "quality": round(passed / total, 4),
        "reliability": round(served, 4),
        "latency_p95_ms": round(p95(model_latency or latencies), 2),
        "cost_per_1k_usd": round(tokens / model_items * USD_PER_1K_TOKENS, 4) if cand["model"] else 0.0,
    }
    return {"candidate": name, "about": cand["about"], "items_checked": total, "model_calls": len(samples),
            "metrics": metrics, "failures": failures, "samples": samples}


def decide(metrics: dict, thresholds: dict) -> dict:
    checks = []
    for metric, value in metrics.items():
        floor = f"{metric}_min" in thresholds
        limit = thresholds[f"{metric}_min" if floor else f"{metric}_max"]
        ok = value >= limit if floor else value <= limit
        checks.append({"metric": metric, "value": value, "limit": limit, "rule": "at least" if floor else "at most", "ok": ok})
    return {"verdict": "SHIP" if all(c["ok"] for c in checks) else "HOLD", "checks": checks}
