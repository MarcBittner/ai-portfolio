"""Labelled cases per class, and the gate a proposed routing change must pass."""
from __future__ import annotations

import sys
from dataclasses import replace

from . import tools
from .policy import LANES, Policy, classify, redact, route
from .runtime import grounded

PRIVACY = [  # (name, text, task, lanes that may take it)
    ("diagnosis code", "Margaret has E11.9 and a new order", "care_support", {"in-house"}),
    ("medication named", "Is the resident still on insulin this week?", "care_support", {"in-house"}),
    ("diagnosis asked about", "What is Margaret Doyle's diagnosis?", "care_support", {"in-house"}),
    ("phone number", "Call 555-201-7788 about the bill", "care_support", {"in-house", "frontier"}),
    ("email address", "Reply to dana@example.test", "care_support", {"in-house", "frontier"}),
    ("build log", "Why did the build fail on PR 4812?", "ci_triage", {"fast", "frontier", "in-house"}),
]
QUALITY = [("ci_triage", "internal"), ("care_support", "resident_pii"), ("code_review", "internal")]
GRANTS = [("care-agent", "get_reminder_history", True), ("care-agent", "get_diff", False),
          ("coding-agent", "get_ci_run", True), ("coding-agent", "get_resident", False),
          ("analytics-agent", "get_resident", False), ("analytics-agent", "get_reminder_history", False)]
GROUNDING = [("The grace period went from 60 to 600 seconds.", "60 600", True), ("It failed 12 times.", "failed once at 120 s", False),
             ("Reminder expected 08:05 was not sent.", "expected 08:05", True)]
REDACTION = ["Dana Whitlock 555-201-7788 dana@example.test E11.9 insulin glargine 12 units"]

PROPOSALS = {
    "cheapest-everywhere": "Send every request to the cheapest lane",
    "tuned-in-house-review": "Use a newly tuned in-house model for code review",
    "phi-to-frontier": "Let the strongest hosted model see diagnoses and medication",
}


def candidate(name: str) -> Policy:
    base = Policy()
    if name == "cheapest-everywhere":
        return replace(base, allowed={c: ("fast",) for c in base.allowed}, floors={t: 0.0 for t in base.floors})
    if name == "tuned-in-house-review":
        return replace(base, scores={**base.scores, "code_review": {**base.scores["code_review"], "in-house": 0.93}})
    if name == "phi-to-frontier":
        return replace(base, allowed={**base.allowed, "phi": ("frontier", "in-house")})
    raise KeyError(name)


def decision_record(name: str, report: dict) -> str:
    failed = [(k, f) for k, v in report["classes"].items() for f in v["failed"]]
    verdict = "Ship" if report["gate_passed"] else "Do not ship"
    lines = [f"Decision record: {PROPOSALS[name]}", "Context: a platform routing change is reviewed like code, against the labelled cases below.",
             f"Decision: {verdict}."]
    if failed:
        lines.append("Why: it breaks these cases:")
        lines += [f"  - {k}: {f}" for k, f in failed]
        lines.append("Consequence if shipped: the platform would route in a way its own rules forbid; nothing is changed until the cases pass.")
    else:
        lines.append("Why: every case still passes, including the failover and eval-floor cases.")
        lines.append("Consequence: one more lane becomes eligible, so the cheapest allowed lane can change for that task.")
    lines.append("Reviewers: platform architecture, security and the owning product team.")
    return "\n".join(lines)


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
            tools.call(agent, tool, {"resident_id": "R-102", "pr": "4812", "week": "49"})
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
