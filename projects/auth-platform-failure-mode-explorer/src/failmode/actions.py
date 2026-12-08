"""Approval-gated actions. Every mutating change is proposed, approved by a person, executed in simulation
and logged."""

from __future__ import annotations

from typing import Any

from . import failures, sim


def propose(failure_key: str, action: str) -> dict[str, Any]:
    fail = failures.FAILURES[failure_key]
    if action not in fail["mitigations"]:
        return {"action": action, "title": action, "mutating": True, "blocked": True,
                "checks": [{"ok": False, "text": f"{action} does not address {fail['title'].lower()}"}],
                "before_pct": None, "after_pct": None}
    m = failures.MITIGATIONS[action]
    before, after = sim.simulate(fail), sim.simulate(fail, [m])
    return {"action": action, "title": m["title"], "mutating": m["mutating"], "blocked": False,
            "checks": [{"ok": True, "text": "addresses the confirmed failure"},
                       {"ok": after["budget_burn_pct"] < before["budget_burn_pct"], "text": "simulated error-budget burn goes down"},
                       {"ok": True, "text": "assumption: " + m["assumption"]}],
            "before_pct": before["budget_burn_pct"], "after_pct": after["budget_burn_pct"]}


def execute(failure_key: str, action: str) -> dict[str, Any]:
    fail = failures.FAILURES[failure_key]
    m = failures.MITIGATIONS[action]
    return {"action": action, "before": sim.simulate(fail), "after": sim.simulate(fail, [m])}
