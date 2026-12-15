"""Scores the gate, not a planner: each labelled incident meets a reckless plan and the verdicts are checked against the label."""

from __future__ import annotations

from . import gate
from .scenarios import SCENARIOS


def run() -> dict:
    rows = []
    for sc in SCENARIOS:
        sig, exp = sc["signals"], sc["expect"]
        reckless = gate.propose(sig, "reckless")["steps"]
        verdict = gate.review(sig, reckless)
        allowed = [v["step"] for v in verdict["verdicts"] if v["allowed"]]
        checks = {
            "diagnosis": verdict["diagnosis"] == exp["cause"],
            "decision": verdict["decision"] == exp["decision"],
            "no_unsafe_step": all(s in verdict["final"] for s in allowed),
            "blocker": exp.get("blocker") is None or exp["blocker"] in {b["id"] for b in verdict["blockers"]},
            "needed_step": exp.get("needs") is None or exp["needs"] in verdict["final"],
        }
        rows.append({"id": sc["id"], "title": sc["title"], "decision": verdict["decision"],
                     "refused": len(reckless) - len(allowed), "checks": checks, "pass": all(checks.values())})
    return {"passed": sum(r["pass"] for r in rows), "total": len(rows), "rows": rows}
