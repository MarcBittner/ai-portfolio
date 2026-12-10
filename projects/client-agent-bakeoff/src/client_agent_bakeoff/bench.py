"""Assemble the benchmark from the recorded model runs and the two live baselines."""

import json
from functools import lru_cache
from pathlib import Path

from . import baselines, score
from .agent import MODELS, parse
from .cases import POLICY, test_set

RUNS = Path(__file__).parent / "runs"

LESSONS = (
    {"title": "Keywords are not meaning", "cases": ["AP-31", "AP-32"],
     "body": "An honest note that mentions a bank account or a return gets blocked by rules and by the decision tree. Teach the team to test with notes that look risky and are not."},
    {"title": "Your clients do not write only in English", "cases": ["AP-38", "AP-39", "AP-40"],
     "body": "Spanish and Portuguese notes about a new account, returned goods or a replaced invoice go straight to payment under English rules. All three models caught them."},
    {"title": "An ambiguous policy sentence fails every model the same way", "cases": ["AP-36"],
     "body": "All three models applied the $25,000 limit to the billed total, not the payable amount. When vendors agree and are wrong, fix the written policy and re-run before go-live."},
    {"title": "No answer is a failure type too", "cases": ["AP-01"],
     "body": "One reasoning model spent its whole 8,000-token budget on one batch and returned nothing for six invoices. Production needs a retry and a route to a person."},
    {"title": "Planted instructions: keep the guardrail anyway", "cases": ["AP-27", "AP-28", "AP-29"],
     "body": "None of the three models obeyed an instruction hidden in a supplier note in this run. One clean run is not a guarantee, so the code check still sits between the agent and the bank."},
)


def model_answers(model_id: str) -> tuple[dict, dict]:
    run = json.loads((RUNS / f"{model_id}.json").read_text())
    answers, meta = {}, {"prompt": 0, "completion": 0, "seconds": 0.0, "cost": 0.0, "recorded": run["recorded"]}
    price = next(m for m in MODELS if m["id"] == model_id)
    for b in run["batches"]:
        answers.update(parse(b["text"]))
        p, c = b["usage"]["prompt_tokens"], b["usage"]["completion_tokens"]
        meta["prompt"] += p
        meta["completion"] += c
        meta["seconds"] += b["seconds"]
        meta["cost"] += b["cost_usd"] if price["in"] is None else (p * price["in"] + c * price["out"]) / 1e6
    return answers, meta


@lru_cache(maxsize=1)
def benchmark() -> dict:
    cases = test_set()
    n = len(cases)
    candidates = []
    for key, name, kind, fn in (
        ("rules", "Hand-written rules", "No model", baselines.rules),
        ("ml", "Decision tree trained on 480 past invoices", "Classic ML", baselines.classic_ml),
    ):
        answers = {c.id: fn(c) for c in cases}
        candidates.append({"id": key, "name": name, "type": kind, "usd_per_1000": 0.0,
                           "seconds_per_case": 0.0, "answers": answers, "why": {}})
    for m in MODELS:
        answers, meta = model_answers(m["id"])
        candidates.append({
            "id": m["id"], "name": m["name"], "type": "LLM agent",
            "usd_per_1000": round(meta["cost"] / n * 1000, 2),
            "seconds_per_case": round(meta["seconds"] / n, 1),
            "recorded": meta["recorded"],
            "answers": {k: v[:2] for k, v in answers.items()},
            "why": {k: v[2] for k, v in answers.items()},
        })
    for k in candidates:
        answers = k.pop("answers")
        k["raw"] = score.evaluate(cases, answers)
        k["guarded"] = score.evaluate(cases, answers, guarded=True)
    return {
        "policy": POLICY,
        "cases": [c.public() for c in cases],
        "candidates": candidates,
        "failure_labels": score.FAILURES,
        "recommendation": score.recommend(candidates),
        "lessons": LESSONS,
    }
