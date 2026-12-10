"""Does an AI-assisted workflow earn its place? Compare changes made with and without it.

The change records are made up and generated from fixed lists so the arithmetic can be checked.
"""

from __future__ import annotations

from statistics import median

MIN_CHANGES = 10


def _changes(days: list[float], incidents: int, reworked: int) -> list[dict]:
    return [{"cycle_days": d, "incident": i < incidents, "reworked": i < reworked} for i, d in enumerate(days)]


WORKFLOWS = [
    {"id": "scoping", "title": "Scoping: draft the ticket breakdown",
     "without": _changes([4, 5, 3, 6, 4, 5, 4, 7, 5, 4, 6, 5], 1, 3),
     "with": _changes([3, 3, 2, 4, 3, 3, 2, 4, 3, 3, 4, 3], 1, 3)},
    {"id": "implementation", "title": "Implementation: agent writes the first pull request",
     "without": _changes([6, 7, 5, 8, 6, 7, 6, 9, 7, 6, 8, 7], 1, 2),
     "with": _changes([3, 4, 3, 4, 3, 4, 3, 5, 4, 3, 4, 4], 4, 5)},
    {"id": "testing", "title": "Testing: generate cases from the loan rules",
     "without": _changes([3, 4, 3, 3, 4, 3, 5, 3, 4, 3, 4, 3], 2, 3),
     "with": _changes([2, 3, 2, 2, 3, 2, 3, 2, 3, 2, 3, 2], 0, 2)},
    {"id": "review", "title": "Review: model pre-review before a person",
     "without": _changes([2, 2, 3, 2, 2, 3, 2, 2, 3, 2, 2, 3], 1, 2),
     "with": _changes([2, 1, 2, 2, 1], 0, 0)},
]


def summarize(changes: list[dict]) -> dict:
    n = len(changes)
    return {
        "changes": n,
        "median_cycle_days": median(c["cycle_days"] for c in changes),
        "incident_rate": round(100 * sum(c["incident"] for c in changes) / n, 1),
        "rework_rate": round(100 * sum(c["reworked"] for c in changes) / n, 1),
    }


def verdict(before: dict, after: dict) -> tuple[str, str]:
    if min(before["changes"], after["changes"]) < MIN_CHANGES:
        return "keep measuring", f"fewer than {MIN_CHANGES} changes on one side, so no call yet"
    faster = after["median_cycle_days"] < before["median_cycle_days"]
    safe = after["incident_rate"] <= before["incident_rate"]
    if faster and safe:
        return "roll out", "cycle time fell and incidents did not rise"
    if faster:
        return "fix before rollout", "faster, but more changes caused incidents"
    return "drop", "no gain in cycle time"


def scorecard() -> list[dict]:
    rows = []
    for w in WORKFLOWS:
        before, after = summarize(w["without"]), summarize(w["with"])
        call, why = verdict(before, after)
        rows.append({"id": w["id"], "title": w["title"], "without": before, "with": after, "verdict": call, "why": why})
    return rows
