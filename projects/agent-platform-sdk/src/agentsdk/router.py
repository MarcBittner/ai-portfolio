"""Model routing with fallbacks and a cost projection.

Prices are illustrative list-price placeholders, not quotes; the point is the mechanism:
route by task class, fall through a chain when a provider is down, and price the result.
"""
from __future__ import annotations

MODELS = {
    "frontier-large": {"in": 3.00, "out": 15.00, "kind": "hosted frontier"},
    "mid-hosted": {"in": 0.40, "out": 1.60, "kind": "hosted mid-size"},
    "open-weight-small": {"in": 0.00, "out": 0.00, "kind": "open weights, self-hosted (this demo's gateway)"},
}
TASKS = {
    "intent_classify": {"chain": ["open-weight-small", "mid-hosted", "frontier-large"],
                        "tokens_in": 120, "tokens_out": 8, "why": "one label out; small is enough"},
    "narrate_support": {"chain": ["mid-hosted", "open-weight-small", "frontier-large"],
                        "tokens_in": 110, "tokens_out": 60, "why": "tone only; code checked"},
    "clinical_summary": {"chain": ["frontier-large", "mid-hosted"],
                         "tokens_in": 220, "tokens_out": 80, "why": "highest stakes wording"},
}


def choose(task: str, down: set[str]) -> dict:
    chain = TASKS[task]["chain"]
    pick = next((m for m in chain if m not in down), None)
    return {"task": task, "chain": chain, "picked": pick,
            "fell_back": pick is not None and pick != chain[0]}


def table(calls_per_day: int, down: set[str]) -> list[dict]:
    rows = []
    for task, spec in TASKS.items():
        r = choose(task, down)
        row = {**r, "why": spec["why"], "monthly_usd": None}
        if r["picked"]:
            m = MODELS[r["picked"]]
            per_call = (spec["tokens_in"] * m["in"] + spec["tokens_out"] * m["out"]) / 1_000_000
            row["monthly_usd"] = round(per_call * calls_per_day * 30, 2)
        rows.append(row)
    return rows


def all_frontier(calls_per_day: int) -> float:
    m = MODELS["frontier-large"]
    return round(sum((s["tokens_in"] * m["in"] + s["tokens_out"] * m["out"]) / 1_000_000
                     * calls_per_day * 30 for s in TASKS.values()), 2)
