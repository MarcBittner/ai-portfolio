"""Labelled pull requests, scored for this reviewer and for a reviewer that reads only the diff."""

from __future__ import annotations

import json

from iamreach import graph, samples
from iamreach.review import review

CLASSES = ("block", "approval", "incomplete", "pass")


def diff_only(plan: dict, live: dict) -> str:
    """The baseline: flag a wildcard or an IAM action in any changed resource."""
    for c in graph.build(plan, live).changed:
        text = json.dumps(c["after"] or {})
        if "*" in text.replace(":*\\\"", "") or "iam:" in str((c["after"] or {}).get("policy", "")):
            return "block"
    return "pass"


def run_eval() -> dict:
    rows = []
    for scenario, (expected, title, _) in samples.SCENARIOS.items():
        for seed in range(len(samples.VARIANTS)):
            plan, live = samples.generate(scenario, seed)
            got = review(plan, live, "eval", title).verdict["decision"]
            rows.append({"scenario": scenario, "seed": seed, "expected": expected, "got": got, "baseline": diff_only(plan, live)})

    def score(key: str) -> dict:
        per = {}
        for c in CLASSES:
            truth = [r for r in rows if r["expected"] == c]
            said = [r for r in rows if r[key] == c]
            hit = sum(1 for r in truth if r[key] == c)
            per[c] = {"cases": len(truth), "found": hit, "recall": round(hit / len(truth), 2) if truth else None,
                      "precision": round(hit / len(said), 2) if said else None}
        return {"correct": sum(1 for r in rows if r[key] == r["expected"]), "total": len(rows),
                "unsafe_passes": sum(1 for r in rows if r[key] == "pass" and r["expected"] != "pass"), "per_class": per}

    reviewer = score("got")
    return {"reviewer": reviewer, "diff_only": score("baseline"), "rows": rows,
            "gate": {"passed": reviewer["correct"] == reviewer["total"] and reviewer["unsafe_passes"] == 0,
                     "rule": "every labelled case correct and no unsafe pass"}}
