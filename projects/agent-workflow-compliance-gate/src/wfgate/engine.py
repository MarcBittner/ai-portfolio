"""Compliance rules for agentic workflows that touch customer data and money."""

from __future__ import annotations

import copy

from .base import finding

TITLE = "Agent workflow compliance gate"
TAGLINE = (
    "Reviews the AI agents and automation workflows a consumer fintech runs on its SaaS stack. Code finds the "
    "compliance problems; a model explains them; the workflow owner approves each fix."
)
COLUMNS = [
    "name",
    "deployed",
    "pii_fields",
    "redaction",
    "audit_log",
    "eval_pass_rate",
    "eval_floor",
    "moves_money",
    "human_approval",
    "mcp_scope",
    "runbook",
]

RULES = {
    "WF-PII-001": {
        "title": "Personal data sent to a model without redaction",
        "severity": 3,
        "meaning": "customer identifiers leave the system in prompts",
    },
    "WF-AUD-001": {
        "title": "No audit log for the workflow",
        "severity": 2,
        "meaning": "an examiner cannot reconstruct what the agent did or why",
    },
    "WF-EVAL-001": {
        "title": "Deployed below its evaluation floor",
        "severity": 2,
        "meaning": "the workflow fails its own regression suite in production",
    },
    "WF-MONEY-001": {
        "title": "Money movement without human approval",
        "severity": 3,
        "meaning": "an agent error or injected instruction could move customer funds",
    },
    "WF-MCP-001": {
        "title": "Admin-scope tool server",
        "severity": 3,
        "meaning": "the agent can call tools that change or delete far more than it needs",
    },
    "WF-RUN-001": {
        "title": "No runbook or decision record",
        "severity": 1,
        "meaning": "the team that inherits the workflow cannot maintain or extend it",
    },
}


def _w(name, deployed, pii, red, aud, ev, floor, money, appr, scope, run):
    return {
        "name": name,
        "deployed": deployed,
        "pii_fields": pii,
        "redaction": red,
        "audit_log": aud,
        "eval_pass_rate": ev,
        "eval_floor": floor,
        "moves_money": money,
        "human_approval": appr,
        "mcp_scope": scope,
        "runbook": run,
    }


CASES = {
    "main": {
        "label": "Automation platform, 6 workflows (several problems)",
        "items": [
            _w("dispute-triage", True, ["ssn_last4", "name"], False, True, 0.95, 0.9, False, False, "read", True),
            _w("card-limit-agent", True, [], False, False, 0.85, 0.9, True, False, "admin", True),
            _w("kyc-doc-summarizer", True, ["dob", "address"], True, True, 0.93, 0.9, False, False, "read", False),
            _w("support-reply-draft", True, [], False, True, 0.97, 0.9, False, False, "read", True),
            _w("payout-reconciler", True, [], False, True, 0.91, 0.9, True, True, "write", True),
            _w("fraud-explainer", True, [], False, True, 0.9, 0.9, False, False, "admin", True),
        ],
    },
    "clean": {
        "label": "Reviewed workflows (no findings)",
        "items": [
            _w("support-reply-draft", True, [], False, True, 0.97, 0.9, False, False, "read", True),
            _w("payout-reconciler", True, ["account_id"], True, True, 0.91, 0.9, True, True, "write", True),
        ],
    },
    "holdout": {
        "label": "Edge cases: not deployed, just under the floor",
        "items": [
            _w("undeployed-draft", False, ["email"], False, True, 0.5, 0.9, False, False, "read", True),
            _w("ledger-sync", True, [], False, True, 0.899, 0.9, True, False, "admin", True),
            _w("batch-notify", True, [], False, False, 0.95, 0.9, False, False, "read", True),
        ],
    },
}

EXPECTED = {
    "main": {
        "WF-PII-001:dispute-triage",
        "WF-MONEY-001:card-limit-agent",
        "WF-MCP-001:card-limit-agent",
        "WF-AUD-001:card-limit-agent",
        "WF-EVAL-001:card-limit-agent",
        "WF-RUN-001:kyc-doc-summarizer",
        "WF-MCP-001:fraud-explainer",
    },
    "clean": set(),
    "holdout": {
        "WF-PII-001:undeployed-draft",
        "WF-EVAL-001:ledger-sync",
        "WF-MONEY-001:ledger-sync",
        "WF-MCP-001:ledger-sync",
        "WF-AUD-001:batch-notify",
    },
}


def check(items: list[dict]) -> list[dict]:
    out = []
    for w in items:
        n = w["name"]
        if w["pii_fields"] and not w["redaction"]:
            out.append(
                finding(
                    RULES,
                    "WF-PII-001",
                    n,
                    {"pii_fields": w["pii_fields"], "count": len(w["pii_fields"])},
                    "redact personal fields before the prompt is built",
                    bonus=len(w["pii_fields"]),
                )
            )
        if not w["audit_log"]:
            out.append(finding(RULES, "WF-AUD-001", n, {"audit_log": False}, "write every agent step to the audit log"))
        if w["deployed"] and w["eval_pass_rate"] < w["eval_floor"]:
            out.append(
                finding(
                    RULES,
                    "WF-EVAL-001",
                    n,
                    {"eval_pass_rate": w["eval_pass_rate"], "eval_floor": w["eval_floor"]},
                    "take the workflow out of production until the suite passes",
                )
            )
        if w["moves_money"] and not w["human_approval"]:
            out.append(
                finding(
                    RULES,
                    "WF-MONEY-001",
                    n,
                    {"moves_money": True, "human_approval": False},
                    "require a person to approve each money movement",
                )
            )
        if w["mcp_scope"] == "admin":
            blocked = "the workflow moves money: the payments owner must agree to the scope change" if w["moves_money"] else None
            out.append(finding(RULES, "WF-MCP-001", n, {"mcp_scope": "admin"}, "reduce the tool server to read scope", blocked))
        if not w["runbook"]:
            out.append(finding(RULES, "WF-RUN-001", n, {"runbook": False}, "write the runbook and a decision record"))
    return out


def apply_fix(items: list[dict], rule: str, subject: str) -> list[dict]:
    out = copy.deepcopy(items)
    w = next(x for x in out if x["name"] == subject)
    if rule == "WF-PII-001":
        w["redaction"] = True
    elif rule == "WF-AUD-001":
        w["audit_log"] = True
    elif rule == "WF-EVAL-001":
        w["deployed"] = False
    elif rule == "WF-MONEY-001":
        w["human_approval"] = True
    elif rule == "WF-MCP-001":
        w["mcp_scope"] = "read"
    elif rule == "WF-RUN-001":
        w["runbook"] = True
    return out
