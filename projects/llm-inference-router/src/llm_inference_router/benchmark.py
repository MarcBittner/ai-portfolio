"""Synthetic labelled benchmark: 8 items per task type, pass/fail per provider, deterministic per seed."""

from __future__ import annotations

from .providers import BY_ID, CATALOGUE, EXPECTED_OUT, TASKS, cost_usd, latency_ms, unit

ITEMS_PER_TASK = 8


def run(seed: int = 0) -> dict:
    quality: dict = {}
    rows = []
    for p in CATALOGUE:
        quality[p.id] = {}
        for t in TASKS:
            passed = 0
            for i in range(ITEMS_PER_TASK):
                difficulty = unit("difficulty", t, i)
                threshold = p.skill[t] + (0.5 - difficulty) * 0.2
                if unit("bench", seed, p.id, t, i) < threshold:
                    passed += 1
            quality[p.id][t] = passed / ITEMS_PER_TASK
        mean_q = sum(quality[p.id].values()) / len(TASKS)
        out = sum(EXPECTED_OUT.values()) / len(TASKS)
        rows.append(
            {
                "provider": p.id,
                "quality": {t: round(v, 3) for t, v in quality[p.id].items()},
                "mean_quality": round(mean_q, 3),
                "latency_ms": latency_ms(BY_ID[p.id], round(out)),
                "cost_per_1k_requests_usd": round(cost_usd(p, 400, round(out)) * 1000, 4),
            }
        )
    return {"seed": seed, "items_per_task": ITEMS_PER_TASK, "rows": rows, "quality": quality}
