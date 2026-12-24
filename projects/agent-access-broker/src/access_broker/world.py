"""Synthetic identities. Agents and services get SPIFFE IDs; each has a human owner and a team."""
from __future__ import annotations

TD = "spiffe://corp.example"

AGENTS = {
    f"{TD}/agent/release-bot": {"name": "release-bot", "kind": "ai-agent", "owner": "dana", "team": "platform",
                                "roles": ["deploy-operator"], "attested": "k8s sa ci/release-bot"},
    f"{TD}/agent/support-triage": {"name": "support-triage", "kind": "ai-agent", "owner": "lee", "team": "support",
                                   "roles": ["support-reader"], "attested": "k8s sa support/triage"},
    f"{TD}/agent/finops-analyst": {"name": "finops-analyst", "kind": "ai-agent", "owner": "kim", "team": "finance",
                                   "roles": ["billing-reader"], "attested": "k8s sa finance/analyst"},
    f"{TD}/agent/code-review-bot": {"name": "code-review-bot", "kind": "ai-agent", "owner": "dana", "team": "platform",
                                    "roles": ["repo-reader"], "attested": "k8s sa ci/review"},
    f"{TD}/svc/backup-job": {"name": "backup-job", "kind": "service", "owner": "sam", "team": "platform",
                             "roles": ["backup-operator"], "attested": "aws role backup-nightly"},
}

HUMANS = {"dana": "platform engineer", "sam": "platform lead (approver)", "lee": "support lead",
          "pat": "security approver for support and finance, and for agents whose owner is the only approver", "kim": "finance analyst"}


def by_name(name: str) -> str:
    for sid, a in AGENTS.items():
        if a["name"] == name:
            return sid
    raise KeyError(name)
