"""Synthetic customers and their answer keys. Inventories live in customers/*.yaml."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

DIR = Path(__file__).parent / "customers"


@dataclass(frozen=True)
class Customer:
    id: str
    title: str
    blurb: str
    guided: bool
    causes: frozenset[str]
    ready_expected: bool = True

    @property
    def text(self) -> str:
        return (DIR / f"{self.id}.yaml").read_text()


CUSTOMERS = {c.id: c for c in [
    Customer("harbor-payments", "Greenfield rollout", "New rollout: nothing deployed yet, the plan and the configuration are generated.", True, frozenset()),
    Customer("meridian-retail", "Everyone is denied", "Pilot configuration deployed; every login fails.", True, frozenset({"SSO_CLAIM_MISMATCH"})),
    Customer("atlas-health", "Healthy deployment", "A configuration that already passes every check: expect no action.", True, frozenset()),
    Customer("lumen-media", "kubectl denied, stale access", "Three faults across Kubernetes, lifetimes and agents.", False,
             frozenset({"K8S_PRINCIPAL_MISSING", "TTL_OVER_POLICY", "AGENT_MISSING"})),
    Customer("nimbus-saas", "Wave two stuck", "A new group, a database with no outbound path, and a static CI token.", False,
             frozenset({"GROUP_UNMAPPED", "AGENT_UNREACHABLE", "MACHINE_STATIC_CRED"})),
    Customer("kestrel-logistics", "Admin everywhere", "Standing admin, no second factor on production and a wildcard vendor role.", False,
             frozenset({"STANDING_PROD_ADMIN", "MFA_OFF_PROD", "WILDCARD_SCOPE"})),
]}
