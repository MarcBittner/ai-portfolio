"""Intake rules an Architecture Review Board applies to new apps, vendors and AI tools."""

from __future__ import annotations

import copy

from .base import finding

TITLE = "Vendor and AI adoption review board"
TAGLINE = (
    "Intake queue for an Architecture Review Board: new SaaS apps, vendors, acquisition integrations and AI tools. "
    "Code checks each request against written standards; a model explains each finding; the board approves, "
    "consolidates or declines."
)
COLUMNS = [
    "name",
    "purchase_decided",
    "catalog_alternatives_reviewed",
    "sso_scim",
    "data_class",
    "dpa_signed",
    "no_training_on_our_data",
    "ai_capability",
    "ai_risk_assessed",
    "catalog_owner",
    "integrations",
    "go_live_requested",
    "arb_approved",
]
MIN_ALTERNATIVES = 3
FULL_BOARD_INTEGRATIONS = 4

RULES = {
    "ARB-CAT-001": {
        "title": "Purchase decided before the app catalog was checked",
        "severity": 2,
        "meaning": "a tool may duplicate one already owned; the board cannot choose to consolidate",
    },
    "ARB-IAM-001": {
        "title": "No SSO and SCIM provisioning",
        "severity": 2,
        "meaning": "access sits outside the identity provider, so joiner-mover-leaver and access reviews miss it",
    },
    "ARB-DATA-001": {
        "title": "Sensitive data without a DPA or a no-training commitment",
        "severity": 3,
        "meaning": "customer or regulated data may be kept or used to train the vendor's models without a contract",
    },
    "ARB-AI-001": {
        "title": "AI capability without an AI risk assessment",
        "severity": 3,
        "meaning": "model access to company data has not been reviewed against the AI management standard",
    },
    "ARB-GO-001": {
        "title": "Go-live requested without board approval",
        "severity": 3,
        "meaning": "the board's decision is being bypassed",
    },
    "ARB-OWN-001": {
        "title": "Go-live requested with no catalog owner",
        "severity": 2,
        "meaning": "the vendor inventory has no accountable owner for renewals, access reviews and offboarding",
    },
}


def _h(name, decided, alts, sso, cls, dpa, notrain, ai, assessed, owner, integ, golive, appr):
    return {
        "name": name,
        "purchase_decided": decided,
        "catalog_alternatives_reviewed": alts,
        "sso_scim": sso,
        "data_class": cls,
        "dpa_signed": dpa,
        "no_training_on_our_data": notrain,
        "ai_capability": ai,
        "ai_risk_assessed": assessed,
        "catalog_owner": owner,
        "integrations": integ,
        "go_live_requested": golive,
        "arb_approved": appr,
    }


CASES = {
    "main": {
        "label": "Intake queue, 6 requests (several problems)",
        "items": [
            _h("ai-meeting-notetaker", True, 1, True, "internal", True, True, False, False, True, 2, False, False),
            _h("acquired-crm-integration", False, 0, False, "customer", True, False, False, False, False, 5, True, False),
            _h("coding-agent-pilot", True, 3, True, "internal", True, True, True, False, True, 2, False, False),
            _h("hr-analytics-saas", True, 4, True, "customer", True, True, True, True, True, 3, True, True),
            _h("design-whiteboard", True, 3, False, "internal", True, True, False, False, True, 2, True, True),
            _h("support-chat-llm", True, 3, True, "customer", False, True, False, False, True, 3, True, False),
        ],
    },
    "clean": {
        "label": "Approved requests (no findings)",
        "items": [
            _h("hr-analytics-saas", True, 4, True, "customer", True, True, True, True, True, 3, True, True),
            _h("expense-tool-trial", False, 0, True, "internal", True, True, False, False, False, 1, False, False),
        ],
    },
    "holdout": {
        "label": "Edge cases: exact limits, full-board threshold",
        "items": [
            _h("contract-ai-reviewer", True, 3, True, "internal", False, False, True, True, False, 4, False, False),
            _h("data-warehouse-connector", True, 2, True, "internal", True, True, False, False, True, 4, True, False),
            _h("customer-survey-tool", False, 0, True, "customer", True, False, False, False, True, 1, False, False),
            _h("browser-ai-assistant", True, 3, True, "internal", True, True, True, False, False, 1, True, True),
        ],
    },
}

EXPECTED = {
    "main": {
        "ARB-CAT-001:ai-meeting-notetaker",
        "ARB-IAM-001:acquired-crm-integration",
        "ARB-DATA-001:acquired-crm-integration",
        "ARB-GO-001:acquired-crm-integration",
        "ARB-OWN-001:acquired-crm-integration",
        "ARB-AI-001:coding-agent-pilot",
        "ARB-IAM-001:design-whiteboard",
        "ARB-DATA-001:support-chat-llm",
        "ARB-GO-001:support-chat-llm",
    },
    "clean": set(),
    "holdout": {
        "ARB-CAT-001:data-warehouse-connector",
        "ARB-GO-001:data-warehouse-connector",
        "ARB-DATA-001:customer-survey-tool",
        "ARB-AI-001:browser-ai-assistant",
        "ARB-OWN-001:browser-ai-assistant",
    },
}


def check(items: list[dict]) -> list[dict]:
    out = []
    for h in items:
        n = h["name"]
        if h["purchase_decided"] and h["catalog_alternatives_reviewed"] < MIN_ALTERNATIVES:
            out.append(
                finding(
                    RULES,
                    "ARB-CAT-001",
                    n,
                    {"catalog_alternatives_reviewed": h["catalog_alternatives_reviewed"], "minimum": MIN_ALTERNATIVES},
                    "compare against at least three catalog entries and record approve, consolidate or decline",
                )
            )
        if not h["sso_scim"]:
            out.append(
                finding(
                    RULES,
                    "ARB-IAM-001",
                    n,
                    {"sso_scim": False},
                    "require SSO through the identity provider and SCIM provisioning",
                )
            )
        if h["data_class"] == "customer" and not (h["dpa_signed"] and h["no_training_on_our_data"]):
            out.append(
                finding(
                    RULES,
                    "ARB-DATA-001",
                    n,
                    {"dpa_signed": h["dpa_signed"], "no_training_on_our_data": h["no_training_on_our_data"]},
                    "sign a DPA and get a written no-training commitment",
                )
            )
        if h["ai_capability"] and not h["ai_risk_assessed"]:
            out.append(
                finding(
                    RULES,
                    "ARB-AI-001",
                    n,
                    {"ai_capability": True, "ai_risk_assessed": False},
                    "complete the AI risk assessment: data reach, actions allowed, logging",
                )
            )
        if h["go_live_requested"] and not h["arb_approved"]:
            k = h["integrations"]
            blocked = (
                f"{k} integrations are affected: the full board votes, not a single approver"
                if k >= FULL_BOARD_INTEGRATIONS
                else None
            )
            out.append(
                finding(
                    RULES,
                    "ARB-GO-001",
                    n,
                    {"integrations": k, "arb_approved": False},
                    "hold go-live until the board approves",
                    blocked,
                    bonus=k,
                )
            )
        if h["go_live_requested"] and not h["catalog_owner"]:
            out.append(
                finding(RULES, "ARB-OWN-001", n, {"catalog_owner": False}, "name an owner in the app catalog")
            )
    return out


def apply_fix(items: list[dict], rule: str, subject: str) -> list[dict]:
    out = copy.deepcopy(items)
    h = next(x for x in out if x["name"] == subject)
    if rule == "ARB-CAT-001":
        h["catalog_alternatives_reviewed"] = MIN_ALTERNATIVES
    elif rule == "ARB-IAM-001":
        h["sso_scim"] = True
    elif rule == "ARB-DATA-001":
        h["dpa_signed"] = h["no_training_on_our_data"] = True
    elif rule == "ARB-AI-001":
        h["ai_risk_assessed"] = True
    elif rule == "ARB-GO-001":
        h["go_live_requested"] = False
    elif rule == "ARB-OWN-001":
        h["catalog_owner"] = True
    return out
