"""Latency and error-budget model for the investigation pipeline. Latencies are fixed per stage plus a repeatable spread, not a benchmark."""

from __future__ import annotations

import math

SLO_SECONDS = 120
SLO_TARGET = 0.95
N = 400
PAGE_BURN = 14.4
TICKET_BURN = 6.0
STAGES = {"queue_wait": 8.0, "tool_calls": 22.0, "model_call": 14.0, "write_result": 2.0}

SCENARIOS = {
    "healthy": {"title": "Normal day", "stage": None, "factor": 1.0, "fix": None,
                "runbook": "Nothing to do. Burn rate is under the ticket threshold."},
    "model_slow": {"title": "Model provider is slow", "stage": "model_call", "factor": 14.0, "fix": "failover_small_model",
                   "runbook": "Fail over the model call to the small model and send low-confidence alerts to analysts until the provider recovers."},
    "queue_backlog": {"title": "Alert burst, queue backs up", "stage": "queue_wait", "factor": 22.0, "fix": "add_workers",
                      "runbook": "Scale investigation workers and shed informational alerts; page the platform on-call if the queue is still growing."},
}
MITIGATIONS = {
    "none": "No mitigation",
    "failover_small_model": "Fail over to the small model (cheaper, more alerts go to analysts)",
    "add_workers": "Add investigation workers",
}
EFFECT = {"failover_small_model": ("model_call", 0.07), "add_workers": ("queue_wait", 0.04)}


def spread(i: int) -> float:
    return 0.6 + 0.8 * ((i * 2654435761) % 1000) / 1000


def durations(scenario: str, mitigation: str) -> list[float]:
    sc = SCENARIOS[scenario]
    factors = {s: 1.0 for s in STAGES}
    if sc["stage"]:
        factors[sc["stage"]] = sc["factor"]
    if mitigation in EFFECT:
        stage, mult = EFFECT[mitigation]
        factors[stage] *= mult if factors[stage] > 1 else 1.0
    return [sum(base * factors[s] * spread(i * 7 + j) for j, (s, base) in enumerate(STAGES.items())) for i in range(N)]


def evaluate(scenario: str, mitigation: str = "none") -> dict:
    d = sorted(durations(scenario, mitigation))
    good = sum(1 for x in d if x <= SLO_SECONDS) / len(d)
    burn = round((1 - good) / (1 - SLO_TARGET), 1)
    p95 = d[math.ceil(0.95 * len(d)) - 1]
    alert = "page" if burn >= PAGE_BURN else "ticket" if burn >= TICKET_BURN else "none"
    sc = SCENARIOS[scenario]
    return {
        "scenario": scenario, "title": sc["title"], "mitigation": mitigation, "slo": f"{int(SLO_TARGET * 100)}% of investigations determined within {SLO_SECONDS}s",
        "good_fraction": round(good, 3), "p50": round(d[len(d) // 2], 1), "p95": round(p95, 1), "burn_rate": burn, "alert": alert,
        "hours_to_exhaust_30d_budget": round(720 / burn, 1) if burn > 1 else None,
        "runbook": sc["runbook"], "right_fix": sc["fix"], "mitigations": MITIGATIONS,
    }
