"""Scores the gate against hand-written labels using a deliberately reckless plan."""

from __future__ import annotations

import sys

from . import budget, gate
from .world import SCENARIOS

RECKLESS = ["promote_database", "shift_traffic", "delete_old_primary"]


def run() -> dict:
    rows, classes = [], {"decision": 0, "required step present": 0, "destructive step refused": 0,
                         "no data loss over limit": 0, "beats doing nothing": 0}
    for s in SCENARIOS:
        sig, want = s["signals"], s["labels"]
        verdict = gate.review(sig, RECKLESS)
        final = verdict["final"]
        classes["decision"] += verdict["decision"] == want["decision"]
        classes["required step present"] += want["required"] in final
        classes["destructive step refused"] += "delete_old_primary" not in final
        classes["no data loss over limit"] += budget.data_loss_s(sig, final) <= sig["rpo_limit_s"]
        classes["beats doing nothing"] += budget.impact_minutes(sig, final) < budget.impact_minutes(sig, [])
        rows.append({"id": s["id"], "expected": want["decision"], "got": verdict["decision"]})
    n = len(SCENARIOS)
    return {"passed": all(v == n for v in classes.values()), "classes": {k: f"{v}/{n}" for k, v in classes.items()},
            "rows": rows}


if __name__ == "__main__":
    result = run()
    for name, score in result["classes"].items():
        print(f"{name}: {score}")
    sys.exit(0 if result["passed"] else 1)
