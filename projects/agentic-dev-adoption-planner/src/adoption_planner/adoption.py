"""Weekly adoption metrics and a rule-based health call with the evidence weeks."""
from __future__ import annotations

from typing import Any

ACTIONS = {
    "bypassing_gateway": "Fix the blocker that makes the gateway fail (see the diagnosis), then rotate the keys used "
                         "as a workaround; re-measure gateway share weekly.",
    "approval_bottleneck": "Tier approvals: auto-approve branch-level work, add approvers for merge, keep deploy with "
                           "two people; set a target wait under 8 hours.",
    "onboarding_gap": "Review workspace templates with the stalled team and pair for one week.",
}


def assess(series: list[dict[str, Any]]) -> dict[str, Any]:
    s = sorted(series, key=lambda r: r["week"])
    last, peak = s[-1], max(r["sessions"] for r in s)
    cause, evidence = "none", []
    first_gw = next((r for r in s if r["via_gateway"] < 80), None)
    if first_gw and last["via_gateway"] < 60:
        cause = "bypassing_gateway"
        evidence = [r for r in s if r["week"] >= first_gw["week"]]
    elif last["approval_wait_h"] >= 2 * s[1]["approval_wait_h"] and last["approval_wait_h"] >= 18:
        cause = "approval_bottleneck"
        evidence = [r for r in s if r["approval_wait_h"] >= 18]
    elif last["sessions"] < 0.9 * peak:
        cause = "onboarding_gap"
        evidence = s[-3:]
    growth = round(last["sessions"] / max(s[0]["sessions"], 1), 1)
    status = "healthy" if cause == "none" else "get-well"
    return {"status": status, "cause": cause, "growth_x": growth, "last": last,
            "evidence_weeks": [r["week"] for r in evidence], "action": ACTIONS.get(cause, "Keep the cadence: "
            "one wave every two weeks, review gateway share and wait time weekly."), "series": s}
