"""The same incidents run by an automated workflow, with and without its two safety settings."""

from .scenarios import SCENARIOS
from .sim import manual_steps, replay

APPROVAL_MINUTES = 3
HUMAN_SEARCH_MINUTES = 20
BY_HAND = ["declare", "deploys", "logs", "database", "status"]


def steps_for(scenario_id, declare, check_first, approval):
    sc = SCENARIOS[scenario_id]
    steps, lines = [], []
    if declare:
        steps += [("declare", 0), ("status", 0)]
        lines.append("Opens the incident and posts the first status update.")
    change = sc["fix"] if check_first else "rollback"
    if check_first:
        steps += [("deploys", 1), ("logs", 0), ("database", 0)]
        lines.append(f"Collects deploys, logs and database state. Matched rule: {sc['guard']}.")
    if approval:
        lines.append(f"Waits {APPROVAL_MINUTES} minutes for a person to approve the change.")
    steps.append((change, 2 + (APPROVAL_MINUTES if approval else 0)))
    lines.append(f"Runs: {change.replace('_', ' ')}.")
    if change != sc["fix"]:
        steps.append((sc["fix"], HUMAN_SEARCH_MINUTES))
        lines.append("The change does not help. A person takes over and finds the cause.")
    return steps, lines


def compare(declare=True, check_first=True, approval=True):
    rows = []
    for sid, sc in SCENARIOS.items():
        hand = replay(sid, manual_steps(BY_HAND + [sc["fix"]]))
        steps, lines = steps_for(sid, declare, check_first, approval)
        auto = replay(sid, steps)
        rows.append({
            "scenario": sid,
            "title": sc["title"],
            "hand_minutes": hand["resolved_minute"],
            "hand_budget_pct": hand["budget_spent_pct"],
            "auto_minutes": auto["resolved_minute"],
            "auto_budget_pct": auto["budget_spent_pct"],
            "wrong_change": any("does not help" in line for line in lines),
            "steps": lines,
        })
    return rows
