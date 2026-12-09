"""Scorecard rules for a small engineering org adopting coding agents, plus a data-pipeline freshness check."""

from __future__ import annotations

import copy

from .base import finding

TITLE = "AI adoption ROI scorecard"
TAGLINE = (
    "Reviews where coding agents are used across a consumer product team and the deal-alert data pipeline. Code "
    "measures the gains and finds the problems; a model explains them; a leader approves each change."
)
COLUMNS = [
    "name",
    "ai_tool_use",
    "measured",
    "cycle_days",
    "baseline_cycle_days",
    "defect_rate",
    "baseline_defect_rate",
    "quality_gate",
    "agent_cost_usd",
    "hours_saved",
    "touches_payments",
    "guardrail_review",
    "freshness_min",
    "freshness_slo_min",
]
HOURLY_USD = 100
DEFECT_MARGIN = 1.25
STALE_INCIDENT_FACTOR = 4

RULES = {
    "AI-BASE-001": {
        "title": "Agents adopted without a baseline",
        "severity": 2,
        "meaning": "no before-and-after comparison is possible, so the gain is a guess",
    },
    "AI-QUAL-001": {
        "title": "Faster delivery with a worse defect rate",
        "severity": 3,
        "meaning": "speed is being bought with quality that members will notice",
    },
    "AI-ROI-001": {
        "title": "Agent spend exceeds the value of hours saved",
        "severity": 2,
        "meaning": "the tooling costs more than the engineering time it frees",
    },
    "AI-SEC-001": {
        "title": "Agents change payment code without a review guardrail",
        "severity": 3,
        "meaning": "an unreviewed agent change could reach member payment flows",
    },
    "AI-FRESH-001": {
        "title": "Deal pipeline is staler than its target",
        "severity": 3,
        "meaning": "members see deals after they have already expired",
    },
}


def _t(name, ai, measured, cyc, bcyc, dfr, bdfr, qg, cost, saved, pay, guard, fresh, slo):
    return {
        "name": name,
        "ai_tool_use": ai,
        "measured": measured,
        "cycle_days": cyc,
        "baseline_cycle_days": bcyc,
        "defect_rate": dfr,
        "baseline_defect_rate": bdfr,
        "quality_gate": qg,
        "agent_cost_usd": cost,
        "hours_saved": saved,
        "touches_payments": pay,
        "guardrail_review": guard,
        "freshness_min": fresh,
        "freshness_slo_min": slo,
    }


CASES = {
    "main": {
        "label": "Engineering org, 6 teams (several problems)",
        "items": [
            _t("deal-ingest", True, True, 4, 6, 3.2, 2.0, False, 900, 30, False, False, 20, 15),
            _t("alerts", True, False, 5, 5, 2.0, 2.0, False, 400, 10, False, False, 10, 15),
            _t("member-app-ios", True, True, 5, 8, 1.0, 1.0, False, 1200, 8, True, False, 0, 60),
            _t("member-app-android", False, False, 7, 7, 1.5, 1.5, False, 0, 0, True, False, 0, 60),
            _t("pricing-data", True, True, 7, 7, 1.0, 1.0, False, 300, 40, True, True, 200, 30),
            _t("growth-experiments", True, True, 3, 5, 0.8, 1.0, True, 200, 20, False, False, 5, 15),
        ],
    },
    "clean": {
        "label": "Same org after fixes (no findings)",
        "items": [
            _t("deal-ingest", True, True, 4, 6, 3.2, 2.0, True, 900, 30, False, False, 15, 15),
            _t("growth-experiments", True, True, 3, 5, 0.8, 1.0, True, 200, 20, False, False, 5, 15),
        ],
    },
    "holdout": {
        "label": "Edge cases: exact limits, no agents but bad numbers",
        "items": [
            _t("booking-flow", True, True, 5, 6, 2.5, 2.0, False, 1000, 10, True, False, 30, 30),
            _t("fare-alerts", False, False, 3, 6, 9.0, 2.0, False, 0, 0, False, False, 121, 30),
            _t("referrals", True, False, 4, 6, 2.51, 2.0, False, 100, 10, False, False, 5, 15),
        ],
    },
}

EXPECTED = {
    "main": {
        "AI-BASE-001:alerts",
        "AI-QUAL-001:deal-ingest",
        "AI-FRESH-001:deal-ingest",
        "AI-ROI-001:member-app-ios",
        "AI-SEC-001:member-app-ios",
        "AI-FRESH-001:pricing-data",
    },
    "clean": set(),
    "holdout": {"AI-SEC-001:booking-flow", "AI-FRESH-001:fare-alerts", "AI-BASE-001:referrals", "AI-QUAL-001:referrals"},
}


def check(items: list[dict]) -> list[dict]:
    out = []
    for t in items:
        n, ai = t["name"], t["ai_tool_use"]
        if ai and not t["measured"]:
            out.append(finding(RULES, "AI-BASE-001", n, {"measured": False}, "record cycle time and defect baselines first"))
        if (
            ai
            and t["cycle_days"] < t["baseline_cycle_days"]
            and t["defect_rate"] > t["baseline_defect_rate"] * DEFECT_MARGIN
            and not t["quality_gate"]
        ):
            out.append(
                finding(
                    RULES,
                    "AI-QUAL-001",
                    n,
                    {
                        "cycle_days": t["cycle_days"],
                        "baseline_cycle_days": t["baseline_cycle_days"],
                        "defect_rate": t["defect_rate"],
                        "baseline_defect_rate": t["baseline_defect_rate"],
                    },
                    "require tests and review before agent changes merge",
                )
            )
        value = t["hours_saved"] * HOURLY_USD
        if ai and t["agent_cost_usd"] > value:
            out.append(
                finding(
                    RULES,
                    "AI-ROI-001",
                    n,
                    {"agent_cost_usd": t["agent_cost_usd"], "value_usd": value},
                    "cap agent spend at half the value of the hours saved",
                )
            )
        if ai and t["touches_payments"] and not t["guardrail_review"]:
            out.append(
                finding(
                    RULES,
                    "AI-SEC-001",
                    n,
                    {"touches_payments": True, "guardrail_review": False},
                    "route agent changes to payment code through security review",
                )
            )
        if t["freshness_min"] > t["freshness_slo_min"]:
            slo = t["freshness_slo_min"]
            blocked = (
                f"{t['freshness_min']} minutes is more than {STALE_INCIDENT_FACTOR} times the target: "
                "run an incident review before changing the pipeline"
                if t["freshness_min"] > STALE_INCIDENT_FACTOR * slo
                else None
            )
            out.append(
                finding(
                    RULES,
                    "AI-FRESH-001",
                    n,
                    {"freshness_min": t["freshness_min"], "freshness_slo_min": slo},
                    "add a freshness alert and backfill the stale window",
                    blocked,
                )
            )
    return out


def apply_fix(items: list[dict], rule: str, subject: str) -> list[dict]:
    out = copy.deepcopy(items)
    t = next(x for x in out if x["name"] == subject)
    if rule == "AI-BASE-001":
        t["measured"] = True
    elif rule == "AI-QUAL-001":
        t["quality_gate"] = True
    elif rule == "AI-ROI-001":
        t["agent_cost_usd"] = t["hours_saved"] * HOURLY_USD // 2
    elif rule == "AI-SEC-001":
        t["guardrail_review"] = True
    elif rule == "AI-FRESH-001":
        t["freshness_min"] = t["freshness_slo_min"]
    return out
