"""Facts that recur across customers become reusable delivery patterns."""
from __future__ import annotations

from typing import Any

from .data import CUSTOMERS
from .extract import extract, tags_of

PLAYBOOK = {
    "tls_inspect": ["Ask on day one whether egress is TLS-inspected and get the CA.",
                    "Bake the CA into the workspace image and test one agent call before any rollout wave."],
    "split_dns": ["Publish the gateway in the zone workspaces resolve.",
                  "Add a resolve-the-gateway check to the template's health probe."],
    "idp": ["Sync groups from the identity provider; map each group to one template and one approver role."],
    "human_gate": ["Define approval tiers up front (read, branch, merge, deploy).",
                   "Track approval wait weekly; alert at 18 hours."],
    "no_audit": ["Turn on the audit sink before the first wave, not after.",
                 "Agree with security which fields an auditor will ask for."],
    "terraform": ["Ship the platform as one versioned module per cloud; customers pin a release."],
    "env_keys": ["Inventory keys in environments, rotate, then block them with the gateway."],
    "compliance": ["Map each control to the artefact that proves it (audit record, policy file, approval log)."],
}


def mine() -> dict[str, Any]:
    seen: dict[str, list[str]] = {}
    for c in CUSTOMERS.values():
        for t in sorted(tags_of(extract(c["notes"]))):
            seen.setdefault(t, []).append(c["id"])
    patterns = [{"tag": t, "seen_in": ids, "steps": PLAYBOOK[t]} for t, ids in sorted(seen.items())
                if len(ids) >= 2 and t in PLAYBOOK]
    emerging = [{"tag": t, "seen_in": ids} for t, ids in sorted(seen.items())
                if len(ids) == 1 and t in PLAYBOOK]
    return {"patterns": patterns, "emerging": emerging}
