"""Synthetic 14-day on-call page log, triaged by the real agent to measure how many pages needed a human."""
from __future__ import annotations

import random
from functools import lru_cache

from .agent import investigate
from .generate import SCENARIOS, build

DAYS = 14
MIX = {"noisy-alert": 0.30, "false-alarm": 0.20, "bad-deploy": 0.10, "gpu-saturation": 0.12, "config-drift": 0.10,
       "dependency-failure": 0.18}
RULES = {
    "noisy-alert": "InferenceGw_ErrorRate_5m",
    "false-alarm": "GpuNode_NotReady",
    "bad-deploy": "InferenceGw_ErrorBudgetFastBurn",
    "gpu-saturation": "InferenceGw_P99_Latency",
    "config-drift": "ArgoCD_OutOfSync_Tier0",
    "dependency-failure": "RpcProxy_ErrorBudgetFastBurn",
}


@lru_cache(maxsize=1)
def report() -> dict:
    rng = random.Random("oncall-14d")
    kinds = list(MIX)
    pages = []
    for _ in range(60):
        kind = rng.choices(kinds, weights=[MIX[k] for k in kinds])[0]
        day = rng.randrange(DAYS)
        hour = rng.choices(range(24), weights=[3 if h < 7 or h >= 22 else 2 for h in range(24)])[0]
        res = investigate(build(kind, rng.randrange(8)))
        pages.append({"day": day, "hour": hour, "rule": RULES[kind], "true_cause": SCENARIOS[kind][1],
                      "triage": res["conclusion"]["cause"], "no_action": res["recommendation"]["no_action"]})
    night = [p for p in pages if p["hour"] < 7 or p["hour"] >= 22]
    closed = [p for p in pages if p["no_action"]]
    by_rule: dict[str, dict] = {}
    for p in pages:
        r = by_rule.setdefault(p["rule"], {"rule": p["rule"], "pages": 0, "no_action": 0})
        r["pages"] += 1
        r["no_action"] += p["no_action"]
    rows = sorted(by_rule.values(), key=lambda r: -r["pages"])
    for r in rows:
        r["automate"] = r["no_action"] >= 3 and r["no_action"] / r["pages"] >= 0.8
    return {
        "synthetic": True, "days": DAYS, "pages": len(pages), "pages_per_day": round(len(pages) / DAYS, 1),
        "night_pages": len(night), "night_no_action": sum(p["no_action"] for p in night),
        "no_action_pages": len(closed), "no_action_pct": round(100 * len(closed) / len(pages), 1),
        "triage_correct_pct": round(100 * sum(p["triage"] == p["true_cause"] for p in pages) / len(pages), 1),
        "by_rule": rows,
        "per_day": [sum(p["day"] == d for p in pages) for d in range(DAYS)],
    }
