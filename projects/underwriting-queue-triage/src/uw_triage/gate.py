"""Release gate for a change to the agent: replay the labelled queue and block anything that loosens a decision."""
from __future__ import annotations

from . import data, rules


def run(version: str) -> dict:
    cases, per_class = [], {k: {"cases": 0, "correct": 0} for k in rules.RANK}
    for sub in data.SUBMISSIONS:
        want = data.LABELS[sub["id"]]
        base = rules.assess(sub)["decision"]
        got = rules.assess(sub, version)["decision"]
        per_class[want]["cases"] += 1
        per_class[want]["correct"] += got == want
        if got != want or got != base:
            cases.append({"id": sub["id"], "name": sub["name"], "premium": sub["premium"], "expected": want, "before": base, "after": got,
                          "looser": rules.RANK[got] < rules.RANK[want]})
    looser = [c for c in cases if c["looser"]]
    wrong = [c for c in cases if c["after"] != c["expected"]]
    return {"version": version, "change": rules.VERSIONS[version], "passed": not wrong, "per_class": per_class, "flips": cases,
            "looser": len(looser), "premium_on_wrong_terms": sum(c["premium"] for c in looser if c["after"] == "quote")}
