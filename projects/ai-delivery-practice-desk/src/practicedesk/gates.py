"""Spec-driven workflow: a work item moves one stage only when that stage's gate passes."""

import re

STAGES = ["spec", "plan", "build", "review", "released"]
CRITERION = re.compile(r"^\s*AC\d+:\s*\S", re.MULTILINE)


def gate(item):
    stage = item["stage"]
    if stage == "spec":
        count = len(CRITERION.findall(item["spec"]))
        return [("Spec has at least two acceptance criteria (lines starting AC1:, AC2:)", count >= 2)]
    if stage == "plan":
        return [("A named engineer approved the plan", bool(item["plan_approver"].strip()))]
    if stage == "build":
        wanted = len(CRITERION.findall(item["spec"]))
        return [
            (f"A test for every acceptance criterion ({item['tests']} of {wanted})", item["tests"] >= wanted),
            (f"Token spend within budget (${item['spend']} of ${item['budget']})", item["spend"] <= item["budget"]),
        ]
    if stage == "review":
        reviewer = item["reviewer"].strip().lower()
        return [("Reviewer is a person who did not run the agent", bool(reviewer) and reviewer != item["author"].lower())]
    return []


def view(item):
    checks = [{"label": label, "ok": ok} for label, ok in gate(item)]
    return {**item, "checks": checks, "can_advance": item["stage"] != "released" and all(c["ok"] for c in checks)}


def advance(item):
    if not view(item)["can_advance"]:
        return False
    item["stage"] = STAGES[STAGES.index(item["stage"]) + 1]
    return True
