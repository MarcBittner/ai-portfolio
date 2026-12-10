"""The pull request the owning team receives. Security proposes; the owner merges."""

from __future__ import annotations

import difflib


def describe(finding: dict, draft: str, result: dict) -> dict:
    diff = "\n".join(difflib.unified_diff(finding["current"].splitlines(), draft.splitlines(), f"a/{finding['repo']}/main.tf", f"b/{finding['repo']}/main.tf", lineterm="", n=3))
    body = "\n".join([
        f"{finding['id']}: {finding['title']}",
        "",
        f"Why: {finding['threat']}",
        f"Evidence: {finding['evidence']}",
        f"Touches: {', '.join(result['resources'])}",
        "Checked: " + "; ".join(c["title"].lower() for c in result["checks"] if c["passed"]) + ".",
        "To undo: revert this pull request and apply.",
        f"Owner: {finding['owner']}. Product Security drafted this and will not merge it.",
    ])
    return {"diff": diff, "body": body}


def approve(finding: dict, result: dict, approver: str) -> tuple[bool, str]:
    who = approver.strip()
    if result["findings"]:
        return False, f"Refused: the gate still has {len(result['findings'])} objection(s)."
    if not who:
        return False, "Refused: an approver is required."
    if who != finding["owner"]:
        return False, f"Refused: only {finding['owner']} can merge changes to {finding['repo']}."
    return True, f"Merged by {who} (simulated)."
