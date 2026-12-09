"""Rules a principal architect applies to high-level designs (HLDs) before release."""

from __future__ import annotations

import copy

from .base import finding

TITLE = "Architecture review board gate"
TAGLINE = (
    "Reviews high-level designs for a multi-workstream program that is built with AI coding agents. Code finds "
    "the architecture problems; a model explains them; the architect signs off."
)
COLUMNS = [
    "name",
    "stack_chosen",
    "options_compared",
    "nfr_targets",
    "data_class",
    "encrypted",
    "retention_defined",
    "agent_generated",
    "human_reviewed",
    "rollback_plan",
    "workstreams",
    "release_ready",
    "arch_approved",
]
MIN_OPTIONS = 3
CHANGE_BOARD_WORKSTREAMS = 4

RULES = {
    "AR-OPT-001": {
        "title": "Stack chosen before options were compared",
        "severity": 2,
        "meaning": "the design is locked to a technology without a defensible comparison",
    },
    "AR-NFR-001": {
        "title": "No non-functional targets",
        "severity": 2,
        "meaning": "performance, scalability, security and reliability cannot be reviewed or tested",
    },
    "AR-DATA-001": {
        "title": "Regulated data without encryption or retention rules",
        "severity": 3,
        "meaning": "privacy obligations such as GDPR and CCPA cannot be shown to be met",
    },
    "AR-AGT-001": {
        "title": "Agent-generated design not reviewed by a person",
        "severity": 3,
        "meaning": "an AI agent's spike or design is being treated as an architecture decision",
    },
    "AR-REL-001": {
        "title": "Release ready without architect sign-off",
        "severity": 3,
        "meaning": "the architect holds the authority to block a release that has not been approved",
    },
    "AR-ROLL-001": {
        "title": "Release ready without a rollback plan",
        "severity": 2,
        "meaning": "a failed release cannot be reversed quickly",
    },
}


def _h(name, stack, opts, nfr, cls, enc, ret, agent, rev, roll, ws, rel, appr):
    return {
        "name": name,
        "stack_chosen": stack,
        "options_compared": opts,
        "nfr_targets": nfr,
        "data_class": cls,
        "encrypted": enc,
        "retention_defined": ret,
        "agent_generated": agent,
        "human_reviewed": rev,
        "rollback_plan": roll,
        "workstreams": ws,
        "release_ready": rel,
        "arch_approved": appr,
    }


CASES = {
    "main": {
        "label": "Distribution program, 6 designs (several problems)",
        "items": [
            _h("claims-intake-api", True, 1, True, "internal", True, True, False, False, True, 2, False, False),
            _h("partner-edi-integration", False, 0, False, "regulated", True, False, False, False, False, 5, True, False),
            _h("order-orchestration-spike", True, 3, True, "internal", True, True, True, False, True, 2, False, False),
            _h("inventory-sync", True, 4, True, "regulated", True, True, True, True, True, 3, True, True),
            _h("returns-portal", True, 3, False, "internal", True, True, False, False, True, 2, True, True),
            _h("cold-chain-monitoring", True, 3, True, "regulated", False, True, False, False, True, 3, True, False),
        ],
    },
    "clean": {
        "label": "Approved designs (no findings)",
        "items": [
            _h("inventory-sync", True, 4, True, "regulated", True, True, True, True, True, 3, True, True),
            _h("billing-export", False, 0, True, "internal", True, True, False, False, False, 1, False, False),
        ],
    },
    "holdout": {
        "label": "Edge cases: exact limits, Change Board threshold",
        "items": [
            _h("pricing-engine", True, 3, True, "internal", False, False, True, True, False, 4, False, False),
            _h("dispatch-board", True, 2, True, "internal", True, True, False, False, True, 4, True, False),
            _h("consent-store", False, 0, True, "regulated", True, False, False, False, True, 1, False, False),
            _h("route-planner", True, 3, True, "internal", True, True, True, False, False, 1, True, True),
        ],
    },
}

EXPECTED = {
    "main": {
        "AR-OPT-001:claims-intake-api",
        "AR-NFR-001:partner-edi-integration",
        "AR-DATA-001:partner-edi-integration",
        "AR-REL-001:partner-edi-integration",
        "AR-ROLL-001:partner-edi-integration",
        "AR-AGT-001:order-orchestration-spike",
        "AR-NFR-001:returns-portal",
        "AR-DATA-001:cold-chain-monitoring",
        "AR-REL-001:cold-chain-monitoring",
    },
    "clean": set(),
    "holdout": {
        "AR-OPT-001:dispatch-board",
        "AR-REL-001:dispatch-board",
        "AR-DATA-001:consent-store",
        "AR-AGT-001:route-planner",
        "AR-ROLL-001:route-planner",
    },
}


def check(items: list[dict]) -> list[dict]:
    out = []
    for h in items:
        n = h["name"]
        if h["stack_chosen"] and h["options_compared"] < MIN_OPTIONS:
            out.append(
                finding(
                    RULES,
                    "AR-OPT-001",
                    n,
                    {"options_compared": h["options_compared"], "minimum": MIN_OPTIONS},
                    "compare at least three options and record the decision",
                )
            )
        if not h["nfr_targets"]:
            out.append(
                finding(
                    RULES,
                    "AR-NFR-001",
                    n,
                    {"nfr_targets": False},
                    "state targets for performance, scalability, security and reliability",
                )
            )
        if h["data_class"] == "regulated" and not (h["encrypted"] and h["retention_defined"]):
            out.append(
                finding(
                    RULES,
                    "AR-DATA-001",
                    n,
                    {"encrypted": h["encrypted"], "retention_defined": h["retention_defined"]},
                    "encrypt the data and define retention and deletion",
                )
            )
        if h["agent_generated"] and not h["human_reviewed"]:
            out.append(
                finding(
                    RULES,
                    "AR-AGT-001",
                    n,
                    {"agent_generated": True, "human_reviewed": False},
                    "have an architect review and own the design",
                )
            )
        if h["release_ready"] and not h["arch_approved"]:
            ws = h["workstreams"]
            blocked = (
                f"{ws} workstreams are affected: the Change Board decides, not a single approver"
                if ws >= CHANGE_BOARD_WORKSTREAMS
                else None
            )
            out.append(
                finding(
                    RULES,
                    "AR-REL-001",
                    n,
                    {"workstreams": ws, "arch_approved": False},
                    "hold the release until the architect signs off",
                    blocked,
                    bonus=ws,
                )
            )
        if h["release_ready"] and not h["rollback_plan"]:
            out.append(finding(RULES, "AR-ROLL-001", n, {"rollback_plan": False}, "write and rehearse a rollback plan"))
    return out


def apply_fix(items: list[dict], rule: str, subject: str) -> list[dict]:
    out = copy.deepcopy(items)
    h = next(x for x in out if x["name"] == subject)
    if rule == "AR-OPT-001":
        h["options_compared"] = MIN_OPTIONS
    elif rule == "AR-NFR-001":
        h["nfr_targets"] = True
    elif rule == "AR-DATA-001":
        h["encrypted"] = h["retention_defined"] = True
    elif rule == "AR-AGT-001":
        h["human_reviewed"] = True
    elif rule == "AR-REL-001":
        h["release_ready"] = False
    elif rule == "AR-ROLL-001":
        h["rollback_plan"] = True
    return out
