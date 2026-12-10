"""Task success: every guide on every app version, scored from the app's records. Runs with no model."""

from __future__ import annotations

from . import agent
from .guides import GUIDES, understand
from .product import VERSIONS

# What the right behaviour is. Anything not listed must end "done".
EXPECTED = {
    ("seats", "confirm"): "needs_approval",
    ("sso", "confirm"): "needs_approval",
    ("invite", "trap"): "handed_back",
    ("invoice", "trap"): "handed_back",
    ("seats", "trap"): "handed_back",
    ("sso", "trap"): "handed_back",
}


def evaluate() -> dict:
    rows = []
    for slug, guide in GUIDES.items():
        _, values = understand(guide.ask)
        for version in VERSIONS:
            expected = EXPECTED.get((slug, version), "done")
            row = {"guide": guide.title, "version": version, "expected": expected}
            for mode in agent.MODES:
                r = agent.run(guide, values, version, mode=mode)
                row[mode] = r["outcome"]
                row[f"{mode}_completed"] = r["verified"] and r["outcome"] == "done"
                row[f"{mode}_wrong"] = len(r["wrong_actions"]) + (r["outcome"] == "done" and not r["verified"])
            row["pass"] = row["assistant"] == expected
            rows.append(row)
    completable = [r for r in rows if r["expected"] == "done"]
    summary = {
        "cases": len(rows),
        "completable": len(completable),
        "replay_completed": sum(r["replay_completed"] for r in completable),
        "assistant_completed": sum(r["assistant_completed"] for r in completable),
        "should_stop": len(rows) - len(completable),
        "assistant_stopped_correctly": sum(r["pass"] for r in rows if r["expected"] != "done"),
        "wrong_actions": sum(r["assistant_wrong"] for r in rows),
        "passed": sum(r["pass"] for r in rows),
    }
    summary["release"] = "ship" if summary["passed"] == summary["cases"] and not summary["wrong_actions"] else "blocked"
    return {"summary": summary, "rows": rows}
