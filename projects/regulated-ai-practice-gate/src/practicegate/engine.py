"""Release rules for custom AI applications delivered inside client cloud environments."""

from __future__ import annotations

import copy

from .base import finding

TITLE = "Regulated AI practice gate"
TAGLINE = (
    "Production safety and governance review for the LLM features, agents and pipelines an AI practice delivers to "
    "healthcare, life-sciences, hospitality and public-sector clients. Code finds the gaps; a model explains them; "
    "the practice lead approves, and every decision lands in a hash-chained audit trail."
)
COLUMNS = [
    "name",
    "kind",
    "touches_regulated_data",
    "identity_mgmt",
    "access_controls",
    "audit_logging",
    "security_review",
    "prod_approved",
    "autonomy",
    "human_oversight",
    "built_by",
    "lead_reviewed",
    "managed_ai_tool",
]

RULES = {
    "PE-SEC-001": {
        "title": "Approved for production without a security review",
        "severity": 3,
        "meaning": "the client's security team has not seen what is about to run in their environment",
    },
    "PE-IAM-001": {
        "title": "Reference architecture gap (identity, access or audit)",
        "severity": 2,
        "meaning": "the deployment does not meet the practice's standard for identity, access and audit logging",
    },
    "PE-AUTO-001": {
        "title": "Autonomous agent without human oversight",
        "severity": 3,
        "meaning": "the agent acts on its own with nobody positioned to catch a wrong action",
    },
    "PE-REV-001": {
        "title": "Consultant-built release not reviewed by the lead",
        "severity": 2,
        "meaning": "smaller projects are meant to be reviewed before production release",
    },
    "PE-TOOL-001": {
        "title": "AI coding tool not on a managed account",
        "severity": 2,
        "meaning": "client code and data pass through accounts the practice cannot govern",
    },
    "PE-DEL-001": {
        "title": "Agent project on the consultant delivery model",
        "severity": 1,
        "meaning": "larger, more complex agent work belongs with a forward deployed engineering team",
    },
}


def _d(name, kind, fin, idp, ac, aud, sec, prod, auto, over, by, rev, tool):
    return {
        "name": name,
        "kind": kind,
        "touches_regulated_data": fin,
        "identity_mgmt": idp,
        "access_controls": ac,
        "audit_logging": aud,
        "security_review": sec,
        "prod_approved": prod,
        "autonomy": auto,
        "human_oversight": over,
        "built_by": by,
        "lead_reviewed": rev,
        "managed_ai_tool": tool,
    }


CASES = {
    "main": {
        "label": "Client engagements across healthcare, life sciences, hospitality and public sector (6 deployments)",
        "items": [
            _d("claims-dashboard", "dashboard", True, True, True, True, True, True, "suggest", True, "consultant", True, True),
            _d(
                "prior-auth-triage-agent",
                "agent",
                True,
                True,
                True,
                False,
                False,
                True,
                "autonomous",
                False,
                "consultant",
                False,
                True,
            ),
            _d(
                "guest-ops-report-automation",
                "automation",
                False,
                False,
                True,
                True,
                True,
                True,
                "act-with-approval",
                True,
                "fde",
                False,
                False,
            ),
            _d(
                "trial-enrollment-dashboard",
                "dashboard",
                True,
                True,
                True,
                True,
                False,
                False,
                "suggest",
                True,
                "consultant",
                False,
                True,
            ),
            _d("booking-concierge-agent", "agent", False, True, True, True, True, True, "autonomous", False, "fde", False, True),
            _d("occupancy-kpi-pack", "dashboard", False, True, True, True, True, True, "suggest", True, "consultant", True, True),
        ],
    },
    "clean": {
        "label": "Reviewed deployments (no findings)",
        "items": [
            _d("claims-dashboard", "dashboard", True, True, True, True, True, True, "suggest", True, "consultant", True, True),
            _d("occupancy-kpi-pack", "dashboard", False, True, True, True, True, True, "suggest", True, "consultant", True, True),
        ],
    },
    "holdout": {
        "label": "Edge cases: oversight present, autonomy on regulated data",
        "items": [
            _d("loyalty-churn-agent", "agent", False, True, True, True, True, True, "autonomous", True, "fde", False, True),
            _d(
                "adverse-event-intake",
                "automation",
                True,
                True,
                False,
                True,
                False,
                False,
                "autonomous",
                False,
                "consultant",
                False,
                True,
            ),
            _d("grant-scoring-agent", "agent", False, True, True, True, True, True, "suggest", True, "consultant", True, False),
        ],
    },
}

EXPECTED = {
    "main": {
        "PE-IAM-001:prior-auth-triage-agent",
        "PE-SEC-001:prior-auth-triage-agent",
        "PE-AUTO-001:prior-auth-triage-agent",
        "PE-REV-001:prior-auth-triage-agent",
        "PE-DEL-001:prior-auth-triage-agent",
        "PE-IAM-001:guest-ops-report-automation",
        "PE-TOOL-001:guest-ops-report-automation",
        "PE-AUTO-001:booking-concierge-agent",
    },
    "clean": set(),
    "holdout": {
        "PE-IAM-001:adverse-event-intake",
        "PE-AUTO-001:adverse-event-intake",
        "PE-DEL-001:grant-scoring-agent",
        "PE-TOOL-001:grant-scoring-agent",
    },
}


def check(items: list[dict]) -> list[dict]:
    out = []
    for d in items:
        n = d["name"]
        if d["prod_approved"] and not d["security_review"]:
            out.append(
                finding(
                    RULES,
                    "PE-SEC-001",
                    n,
                    {"prod_approved": True, "security_review": False},
                    "run the client security review before release",
                )
            )
        missing = [k for k in ("identity_mgmt", "access_controls", "audit_logging") if not d[k]]
        if missing:
            out.append(
                finding(
                    RULES,
                    "PE-IAM-001",
                    n,
                    {"missing": missing, "missing_count": len(missing)},
                    "bring the deployment up to the reference architecture",
                    bonus=len(missing),
                )
            )
        if d["autonomy"] == "autonomous" and not d["human_oversight"]:
            blocked = (
                "the deployment works on regulated data (PHI or citizen records): "
                "the client compliance officer must agree to the change"
                if d["touches_regulated_data"]
                else None
            )
            out.append(
                finding(
                    RULES,
                    "PE-AUTO-001",
                    n,
                    {"autonomy": "autonomous", "human_oversight": False},
                    "change the agent to act only with approval",
                    blocked,
                )
            )
        if d["built_by"] == "consultant" and d["prod_approved"] and not d["lead_reviewed"]:
            out.append(
                finding(
                    RULES,
                    "PE-REV-001",
                    n,
                    {"built_by": "consultant", "lead_reviewed": False},
                    "have the practice lead review the work",
                )
            )
        if not d["managed_ai_tool"]:
            out.append(finding(RULES, "PE-TOOL-001", n, {"managed_ai_tool": False}, "move the work to a managed AI tool account"))
        if d["kind"] == "agent" and d["built_by"] == "consultant":
            out.append(
                finding(
                    RULES,
                    "PE-DEL-001",
                    n,
                    {"kind": "agent", "built_by": "consultant"},
                    "hand the build to the forward deployed engineering team",
                )
            )
    return out


def apply_fix(items: list[dict], rule: str, subject: str) -> list[dict]:
    out = copy.deepcopy(items)
    d = next(x for x in out if x["name"] == subject)
    if rule == "PE-SEC-001":
        d["security_review"] = True
    elif rule == "PE-IAM-001":
        d["identity_mgmt"] = d["access_controls"] = d["audit_logging"] = True
    elif rule == "PE-AUTO-001":
        d["autonomy"] = "act-with-approval"
    elif rule == "PE-REV-001":
        d["lead_reviewed"] = True
    elif rule == "PE-TOOL-001":
        d["managed_ai_tool"] = True
    elif rule == "PE-DEL-001":
        d["built_by"] = "fde"
    return out
