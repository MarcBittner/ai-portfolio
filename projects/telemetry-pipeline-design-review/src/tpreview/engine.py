"""Rules a principal architect applies to design records for a multi-tenant telemetry platform before release."""

from __future__ import annotations

import copy

from .base import finding

TITLE = "Telemetry pipeline design review"
TAGLINE = (
    "Reviews design records for a multi-tenant log and metrics platform (ingest, Kafka, storage, query) that "
    "several engineering orgs change at once and that AI agents help draft. Code finds the architecture problems; "
    "a model explains them; the architect signs off."
)
COLUMNS = [
    "name",
    "orgs_affected",
    "stack_chosen",
    "options_compared",
    "nfr_targets",
    "tenant_isolation",
    "agent_drafted",
    "human_reviewed",
    "gitops_delivery",
    "rollback_plan",
    "release_ready",
    "arch_approved",
]
MIN_OPTIONS = 3
COMMITTEE_ORGS = 4

RULES = {
    "TP-OPT-001": {
        "title": "Stack chosen before build, buy and open-source options were compared",
        "severity": 2,
        "meaning": "the design is locked to a technology without a defensible comparison",
    },
    "TP-NFR-001": {
        "title": "No targets for ingest rate, consumer lag, availability or cost",
        "severity": 2,
        "meaning": "the non-functional requirements cannot be reviewed, load tested or operated against",
    },
    "TP-TEN-001": {
        "title": "Tenant data path without isolation",
        "severity": 3,
        "meaning": "one customer's telemetry or load can reach, or starve, another customer in a shared pipeline",
    },
    "TP-AGT-001": {
        "title": "AI-drafted design not reviewed by a person",
        "severity": 3,
        "meaning": "an agent's draft is being treated as an architecture decision",
    },
    "TP-REL-001": {
        "title": "Release ready without architect sign-off",
        "severity": 3,
        "meaning": "the architect holds the authority to block a change that has not been approved",
    },
    "TP-GIT-001": {
        "title": "Release applied by hand, not through a reviewed Git change",
        "severity": 2,
        "meaning": "the change has no pull request, automated checks or one-step revert",
    },
    "TP-ROLL-001": {
        "title": "Release ready without a rollback plan",
        "severity": 2,
        "meaning": "a failed rollout cannot be reversed quickly",
    },
}


def _d(name, orgs, stack, opts, nfr, ten, agent, rev, git, roll, rel, appr):
    return {
        "name": name,
        "orgs_affected": orgs,
        "stack_chosen": stack,
        "options_compared": opts,
        "nfr_targets": nfr,
        "tenant_isolation": ten,
        "agent_drafted": agent,
        "human_reviewed": rev,
        "gitops_delivery": git,
        "rollback_plan": roll,
        "release_ready": rel,
        "arch_approved": appr,
    }


CASES = {
    "main": {
        "label": "Platform roadmap, 6 designs across orgs (several problems)",
        "items": [
            _d("ingest-gateway-quota", 2, True, 1, True, True, False, False, True, True, False, False),
            _d("kafka-topic-per-tenant-migration", 5, False, 0, False, False, False, False, False, False, True, False),
            _d("log-parser-agent-spike", 2, True, 3, True, True, True, False, True, True, False, False),
            _d("retention-tiering", 3, True, 4, True, True, True, True, True, True, True, True),
            _d("query-cache-layer", 2, True, 3, False, True, False, False, True, True, True, True),
            _d("alert-routing-k8s-rollout", 3, True, 3, True, False, False, False, False, True, True, False),
        ],
    },
    "clean": {
        "label": "Approved designs (no findings)",
        "items": [
            _d("retention-tiering", 3, True, 4, True, True, True, True, True, True, True, True),
            _d("billing-meter-export", 1, False, 0, True, True, False, False, False, False, False, False),
        ],
    },
    "holdout": {
        "label": "Edge cases: exact limits, committee threshold",
        "items": [
            _d("sampling-controller", 4, True, 3, True, True, False, False, True, True, True, False),
            _d("schema-registry-upgrade", 2, True, 3, True, False, False, False, True, True, False, False),
            _d("usage-forecast", 1, False, 0, True, True, False, False, True, True, False, False),
            _d("rule-engine-agent", 1, True, 3, True, True, True, False, True, False, True, True),
        ],
    },
}

EXPECTED = {
    "main": {
        "TP-OPT-001:ingest-gateway-quota",
        "TP-NFR-001:kafka-topic-per-tenant-migration",
        "TP-TEN-001:kafka-topic-per-tenant-migration",
        "TP-REL-001:kafka-topic-per-tenant-migration",
        "TP-GIT-001:kafka-topic-per-tenant-migration",
        "TP-ROLL-001:kafka-topic-per-tenant-migration",
        "TP-AGT-001:log-parser-agent-spike",
        "TP-NFR-001:query-cache-layer",
        "TP-TEN-001:alert-routing-k8s-rollout",
        "TP-REL-001:alert-routing-k8s-rollout",
        "TP-GIT-001:alert-routing-k8s-rollout",
    },
    "clean": set(),
    "holdout": {
        "TP-REL-001:sampling-controller",
        "TP-TEN-001:schema-registry-upgrade",
        "TP-AGT-001:rule-engine-agent",
        "TP-ROLL-001:rule-engine-agent",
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
                    "TP-OPT-001",
                    n,
                    {"options_compared": h["options_compared"], "minimum": MIN_OPTIONS},
                    "compare at least three options, including build versus buy, and record the decision",
                )
            )
        if not h["nfr_targets"]:
            out.append(
                finding(
                    RULES,
                    "TP-NFR-001",
                    n,
                    {"nfr_targets": False},
                    "state targets for ingest rate, consumer lag, availability and cost per GB",
                )
            )
        if not h["tenant_isolation"]:
            out.append(
                finding(
                    RULES,
                    "TP-TEN-001",
                    n,
                    {"tenant_isolation": False},
                    "scope topics, quotas and access rules per tenant",
                )
            )
        if h["agent_drafted"] and not h["human_reviewed"]:
            out.append(
                finding(
                    RULES,
                    "TP-AGT-001",
                    n,
                    {"agent_drafted": True, "human_reviewed": False},
                    "have an architect review and own the design",
                )
            )
        if h["release_ready"] and not h["arch_approved"]:
            orgs = h["orgs_affected"]
            blocked = (
                f"{orgs} engineering orgs are affected: the Technical Leadership Committee decides, not a single approver"
                if orgs >= COMMITTEE_ORGS
                else None
            )
            out.append(
                finding(
                    RULES,
                    "TP-REL-001",
                    n,
                    {"orgs_affected": orgs, "arch_approved": False},
                    "hold the release until the architect signs off",
                    blocked,
                    bonus=orgs,
                )
            )
        if h["release_ready"] and not h["gitops_delivery"]:
            out.append(
                finding(RULES, "TP-GIT-001", n, {"gitops_delivery": False}, "ship it as a reviewed Git change the cluster pulls")
            )
        if h["release_ready"] and not h["rollback_plan"]:
            out.append(finding(RULES, "TP-ROLL-001", n, {"rollback_plan": False}, "write and rehearse a rollback plan"))
    return out


def apply_fix(items: list[dict], rule: str, subject: str) -> list[dict]:
    out = copy.deepcopy(items)
    h = next(x for x in out if x["name"] == subject)
    if rule == "TP-OPT-001":
        h["options_compared"] = MIN_OPTIONS
    elif rule == "TP-NFR-001":
        h["nfr_targets"] = True
    elif rule == "TP-TEN-001":
        h["tenant_isolation"] = True
    elif rule == "TP-AGT-001":
        h["human_reviewed"] = True
    elif rule == "TP-REL-001":
        h["release_ready"] = False
    elif rule == "TP-GIT-001":
        h["gitops_delivery"] = True
    elif rule == "TP-ROLL-001":
        h["rollback_plan"] = True
    return out
