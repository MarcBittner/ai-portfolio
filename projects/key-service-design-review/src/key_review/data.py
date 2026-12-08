"""Three fictional RFCs for a signing and key-management service. No real system is described."""

from __future__ import annotations

import copy
from typing import Any


def good_design() -> dict[str, Any]:
    return {
        "keys": {"storage": "enclave", "exportable": False, "per_tenant": True},
        "attestation": {"verified_before_release": True},
        "signing": {"approvals_required": 2, "approver_roles": ["engineering", "security"],
                    "auth": "mtls+signed", "replay_protection": True, "rate_limit_per_key": True},
        "policy": {"default": "deny", "admin_override": {"exists": True, "requires_quorum": True, "alerts": True}},
        "backup": {"shares": 5, "threshold": 3, "holder_teams": ["security", "ops", "legal", "exec", "infra"],
                   "restore_drill_days": 90},
        "rotation": {"days": 180, "runbook": True},
        "audit": {"append_only": True, "hash_chained": True, "external_sink": True},
        "logging": {"redaction": True},
        "rollout": {"canary": True, "rollback_plan": True, "feature_flag": True},
        "supply_chain": {"pinned": True, "signed_builds": True},
        "testing": {"threat_model": True, "fuzz": True},
        "incident": {"oncall": True, "compromise_runbook": True, "revoke_minutes": 15},
    }


def _notes(*lines: str) -> list[dict[str, str]]:
    return [{"id": f"n{i}", "text": t} for i, t in enumerate(lines, 1)]


def _rfc(rid: str, title: str, summary: str, notes: list[dict[str, str]], **patch: Any) -> dict[str, Any]:
    d = good_design()
    for path, val in patch.items():
        cur = d
        *head, last = path.split("__")
        for p in head:
            cur = cur[p]
        cur[last] = val
    return {"id": rid, "title": title, "summary": summary, "notes": notes, "design": d}


RFCS: dict[str, dict[str, Any]] = {r["id"]: r for r in [
    _rfc("enclave-signer", "RFC 41: Enclave signing service, general availability",
         "Moves signing into attested enclaves for all tenants. Mostly complete; two process gaps.",
         _notes("Private keys stay inside the enclave and cannot be exported.",
                "Every signature needs two approvals from different roles (dual control).",
                "Policy is deny by default; the break-glass override needs a quorum and pages security.",
                "Audit entries are hash-chained, append-only and shipped to a separate account.",
                "Keys rotate every 180 days; the rotation runbook is in the appendix.",
                "Input hardening is planned for the next quarter."),
         rotation__runbook=False, testing__fuzz=False),
    _rfc("tx-signer-v2", "RFC 57: Fast-path transaction signer",
         "Adds a low-latency signing path for trusted clients. Prose promises hold; the design does not keep them.",
         _notes("Private keys never leave the enclave.",
                "Dual control applies to every signature, with approvals from two roles.",
                "The service is deny by default.",
                "All fields are scrubbed before logging; no key material reaches logs.",
                "Audit trail is tamper-evident.",
                "We will roll back by redeploying the previous image if needed."),
         keys__exportable=True, keys__per_tenant=False, signing__approvals_required=1,
         signing__approver_roles=["engineering"], policy__default="allow",
         logging__redaction=False, audit__hash_chained=False, rollout__rollback_plan=False,
         rollout__canary=False),
    _rfc("key-backup-rework", "RFC 63: Key backup and recovery rework",
         "Replaces the offline backup with split shares. Recovery claims have never been exercised.",
         _notes("Backups use Shamir shares so no single person can restore a key.",
                "The restore procedure is tested every quarter (drill).",
                "Audit entries are append-only and immutable.",
                "Recovery is run by the operations team on call."),
         backup__holder_teams=["ops"], backup__restore_drill_days=None, audit__hash_chained=False,
         incident__compromise_runbook=False, incident__revoke_minutes=240),
]}


def get_rfc(rid: str) -> dict[str, Any]:
    return copy.deepcopy(RFCS[rid])


def rfc_summary(r: dict[str, Any]) -> dict[str, str]:
    return {"id": r["id"], "title": r["title"], "summary": r["summary"]}
