"""Synthetic k6-style run summaries for five fictional services, regenerated from (scenario, seed)."""
from __future__ import annotations

import random
from typing import Any

SERVICES = {
    "package-registry": {"service": "package-registry-api", "endpoint": "GET /v2/blobs/:digest", "p95": 180.0, "err": 0.2, "rps": 120},
    "code-search": {"service": "code-search-service", "endpoint": "POST /search", "p95": 420.0, "err": 0.3, "rps": 40},
    "pipeline-scheduler": {"service": "pipeline-scheduler", "endpoint": "POST /jobs/enqueue", "p95": 95.0, "err": 0.1, "rps": 300},
}

SCENARIOS: dict[str, dict[str, Any]] = {
    "clean": {"service": "package-registry", "title": "Routine change, nothing moved", "expect": "pass"},
    "quiet-regression": {"service": "code-search", "title": "20-30% slower but still under the threshold", "expect": "fail"},
    "error-creep": {"service": "pipeline-scheduler", "title": "Latency flat, errors climbing", "expect": "fail"},
    "noisy-runner": {"service": "package-registry", "title": "Slower by a few percent on a noisy baseline", "expect": "no-fail"},
    "saturation": {"service": "code-search", "title": "Passes at target load, no headroom left", "expect": "warn"},
}
RAMP_VUS = [10, 20, 30, 40, 60, 80, 100, 130, 160]


def _ramp(rng: random.Random, svc: dict, knee_rps: float) -> list[dict[str, float]]:
    per_vu = svc["rps"] / 40
    out = []
    for v in RAMP_VUS:
        rps = min(v * per_vu, knee_rps) * (1 + rng.gauss(0, 0.01))
        over = max(0.0, v * per_vu - knee_rps) / knee_rps
        p95 = svc["p95"] * (0.9 + 0.1 * v / 160 + 3.5 * over * over + 1.2 * over) * (1 + rng.gauss(0, 0.02))
        out.append({"vus": v, "rps": round(rps, 1), "p95_ms": round(p95, 1)})
    return out


def build(scenario: str, seed: int = 0) -> dict[str, Any]:
    spec = SCENARIOS[scenario]
    svc = SERVICES[spec["service"]]
    rng = random.Random(f"{scenario}:{seed}")
    base, err0, target = svc["p95"], svc["err"], svc["rps"]
    cv = 0.12 if scenario == "noisy-runner" else 0.03
    baseline = [{"run": f"main-{i + 1}", "p95_ms": round(base * (1 + rng.gauss(0, cv)), 1),
                 "err_pct": round(max(0.0, err0 * (1 + rng.gauss(0, 0.15))), 3), "rps": round(target * (1 + rng.gauss(0, 0.01)), 1)}
                for i in range(12)]
    thr_p95, thr_err = round(base * 1.25), 1.0
    factor, err = 1 + rng.gauss(0, 0.02), err0
    knee = target * 3.0
    if scenario == "quiet-regression":
        factor, thr_p95 = 1.20 + rng.uniform(0.0, 0.10), round(base * 1.6)
    elif scenario == "error-creep":
        err = round(rng.uniform(1.5, 2.5), 3)
    elif scenario == "noisy-runner":
        factor, thr_p95 = 1.08 + rng.gauss(0, 0.02), round(base * 2)
    elif scenario == "saturation":
        knee = target * rng.uniform(1.08, 1.18)
    cand = {"run": "mr-4821", "p95_ms": round(base * factor, 1), "err_pct": err, "rps": round(target * (1 + rng.gauss(0, 0.01)), 1)}
    cand["p50_ms"] = round(cand["p95_ms"] * 0.38, 1)
    cand["p99_ms"] = round(cand["p95_ms"] * 1.55, 1)
    return {"scenario": scenario, "seed": seed, "title": spec["title"], "service": svc["service"], "endpoint": svc["endpoint"],
            "target_rps": target, "thresholds": {"p95_ms": thr_p95, "err_pct": thr_err},
            "baseline": baseline, "candidate": cand, "ramp": _ramp(rng, svc, knee)}


def catalog() -> list[dict[str, str]]:
    return [{"id": k, "title": v["title"], "service": SERVICES[v["service"]]["service"]} for k, v in SCENARIOS.items()]
