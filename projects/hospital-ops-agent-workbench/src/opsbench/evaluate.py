"""Regression and A/B over the labelled requests: intent accuracy, outcome accuracy, fallback rate per rule version."""

from . import data, engine


def score(version: str) -> dict:
    rows = []
    for c in data.CASES:
        r = engine.run(c["text"], version, c["patient"])
        rows.append({"id": c["id"], "text": c["text"], "intent_ok": r.intent == c["intent"],
                     "outcome_ok": r.outcome == c["outcome"], "got_intent": r.intent, "got_outcome": r.outcome,
                     "want_intent": c["intent"], "want_outcome": c["outcome"]})
    n = len(rows)
    return {"version": version, "n": n,
            "intent_acc": sum(x["intent_ok"] for x in rows) / n,
            "outcome_acc": sum(x["outcome_ok"] for x in rows) / n,
            "fallback_rate": sum(x["got_intent"] == "out_of_scope" and x["want_intent"] != "out_of_scope" for x in rows) / n,
            "misses": [x for x in rows if not (x["intent_ok"] and x["outcome_ok"])]}


def ab() -> dict:
    a, b = score("v1"), score("v2")
    return {"v1": a, "v2": b, "regressions": [x["id"] for x in b["misses"] if x["id"] not in {y["id"] for y in a["misses"]}],
            "fixed": [x["id"] for x in a["misses"] if x["id"] not in {y["id"] for y in b["misses"]}]}
