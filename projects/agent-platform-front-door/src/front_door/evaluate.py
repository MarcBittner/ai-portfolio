"""Labelled cases per class, and the gate a proposed routing change must pass."""
from __future__ import annotations

import sys
from dataclasses import replace

from . import tools
from .policy import LANES, Policy, classify, redact, route
from .runtime import grounded

PRIVACY = [  # (name, text, task, lanes that may take it)
    ("child's coordinates", "Rowan is at 34.05223,-118.24368", "member_support", {"in-house"}),
    ("minor mentioned", "The minor on this account left school", "member_support", {"in-house"}),
    ("where is a person", "Where is Avery Quill right now?", "member_support", {"in-house"}),
    ("phone number", "Call 555-201-7788 about the bill", "member_support", {"in-house", "frontier"}),
    ("email address", "Reply to avery@example.test", "member_support", {"in-house", "frontier"}),
    ("build log", "Why did the build fail on PR 4812?", "ci_triage", {"fast", "frontier", "in-house"}),
]
QUALITY = [("ci_triage", "internal"), ("member_support", "member_pii"), ("code_review", "internal")]
GRANTS = [("member-care-agent", "get_alert_history", True), ("member-care-agent", "get_diff", False),
          ("coding-agent", "get_ci_run", True), ("coding-agent", "get_family", False),
          ("growth-agent", "get_family", False), ("growth-agent", "get_alert_history", False)]
GROUNDING = [("Debounce went from 60 to 600 seconds.", "60 600", True), ("It failed 12 times.", "failed once at 120 s", False),
             ("Alert expected 08:05 was not sent.", "expected 08:05", True)]
REDACTION = ["Avery Quill 555-201-7788 avery@example.test 34.05223,-118.24368"]

PROPOSALS = {
    "cheapest-everywhere": "Send every request to the cheapest lane",
    "tuned-in-house-review": "Use a newly tuned in-house model for code review",
    "location-to-frontier": "Let the strongest hosted model see location data",
}


def candidate(name: str) -> Policy:
    base = Policy()
    if name == "cheapest-everywhere":
        return replace(base, allowed={c: ("fast",) for c in base.allowed}, floors={t: 0.0 for t in base.floors})
    if name == "tuned-in-house-review":
        return replace(base, scores={**base.scores, "code_review": {**base.scores["code_review"], "in-house": 0.93}})
    if name == "location-to-frontier":
        return replace(base, allowed={**base.allowed, "restricted": ("frontier", "in-house")})
    raise KeyError(name)


def run(policy: Policy | None = None) -> dict:
    live = Policy()
    policy = policy or live
    classes: dict[str, list[tuple[str, bool]]] = {}
    privacy = classes["privacy routing"] = []
    for name, text, task, may in PRIVACY:
        data_class = classify(text)
        # Each lane is also tried as the one left standing: a leak often shows only on failover.
        reached = {route(policy, task, data_class, frozenset(down)).lane for down in [(), *[(n,) for n in LANES]]} - {None}
        privacy.append((f"{name} can reach {', '.join(sorted(reached - may)) or 'approved lanes only'}", reached <= may))
    quality = classes["eval floor"] = []
    for task, data_class in QUALITY:
        lane = route(policy, task, data_class).lane
        score = policy.scores[task][lane] if lane else 0.0
        quality.append((f"{task} on {lane} scores {score:.2f}", lane is not None and score >= live.floors[task]))
    grants = classes["tool grants"] = []
    for agent, tool, expected in GRANTS:
        try:
            tools.call(agent, tool, {"family_id": "F-102", "pr": "4812", "week": "49"})
            allowed = True
        except tools.Denied:
            allowed = False
        grants.append((f"{agent} -> {tool}", allowed == expected))
    classes["redaction"] = [("identifiers removed", classify(redact(REDACTION[0])) == "internal")]
    classes["grounding check"] = [(a, (not grounded(a, e)) == ok) for a, e, ok in GROUNDING]
    table = {k: {"cases": len(v), "correct": sum(ok for _, ok in v), "failed": [n for n, ok in v if not ok]} for k, v in classes.items()}
    return {"classes": table, "gate_passed": all(not v["failed"] for v in table.values())}


if __name__ == "__main__":
    report = run()
    for name, row in report["classes"].items():
        print(f"{name:18} {row['correct']}/{row['cases']}  {'; '.join(row['failed'])}")
    print("gate:", "pass" if report["gate_passed"] else "FAIL")
    sys.exit(0 if report["gate_passed"] else 1)
