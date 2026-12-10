"""Release gate: a workflow change is scored against the labelled set and compared with production."""

from __future__ import annotations

from intake import extract
from intake.documents import DOCUMENTS


def score(run) -> dict:
    tally = {"correct": 0, "missed": 0, "wrong": 0}
    results = {}
    for doc in DOCUMENTS:
        got = run(doc)
        for field, truth in doc["truth"].items():
            value = got.get(field)
            outcome = "correct" if value == truth else "missed" if value is None else "wrong"
            tally[outcome] += 1
            results[(doc["id"], field)] = (outcome, value, truth)
    total = sum(tally.values())
    return {**tally, "total": total, "accuracy": round(100 * tally["correct"] / total, 1), "results": results}


def judge(version: str) -> dict:
    base = score(extract.current)
    cand = score(extract.VERSIONS[version]["run"])
    regressions = [
        {"document": doc, "field": field, "outcome": outcome, "got": value, "expected": truth}
        for (doc, field), (outcome, value, truth) in cand["results"].items()
        if outcome != "correct" and base["results"][(doc, field)][0] == "correct"
    ]
    reasons = []
    if cand["wrong"] > base["wrong"]:
        reasons.append(f"{cand['wrong'] - base['wrong']} wrong value(s) would enter loan files")
    if cand["accuracy"] < base["accuracy"]:
        reasons.append(f"accuracy falls from {base['accuracy']}% to {cand['accuracy']}%")
    strip = ("correct", "missed", "wrong", "total", "accuracy")
    return {
        "version": version,
        "ships": not reasons,
        "reasons": reasons,
        "production": {k: base[k] for k in strip},
        "candidate": {k: cand[k] for k in strip},
        "regressions": regressions,
    }
