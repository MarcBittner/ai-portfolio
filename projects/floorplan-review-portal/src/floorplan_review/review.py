"""Compare a reviewer's judgments with the answer key."""

from .checks import kind, run_checks
from .drawing import from_dxf, to_dxf
from .tasks import Task

VERDICTS = ("major", "minor", "false_alarm")
MAJOR = {"missing-room", "overlap", "unreachable", "through-bedroom", "turning-space"}


def key_verdict(finding: dict, task: Task) -> str:
    rule, room = finding["rule"], finding["element"]
    if rule == "no-window":
        return "false_alarm" if kind(room) in ("Bathroom", "Storage") else "major"
    if rule == "turning-space":
        return "false_alarm" if room == "Storage" else "major"
    if rule == "door-width":
        if room.endswith("Storage"):
            return "minor"
        return "major" if task.barrier_free else "minor"
    if rule in ("daylight", "room-area"):
        return "minor"
    return "major" if rule in MAJOR else "minor"


def findings_for(task: Task, side: str) -> list:
    return run_checks(from_dxf(to_dxf(getattr(task, side))), task)


def score(task: Task, preferred: str, triage: dict) -> dict:
    rows = []
    for side in ("a", "b"):
        for f in findings_for(task, side):
            key = key_verdict(f, task)
            yours = triage.get(f"{side}/{f['id']}")
            rows.append({"side": side, **f, "yours": yours, "key": key, "agree": yours == key})
    agreed = sum(r["agree"] for r in rows)
    return {"rows": rows, "agreed": agreed, "total": len(rows), "preferred": preferred,
            "key_preferred": task.preferred, "why": task.why,
            "preference_agrees": preferred == task.preferred}
