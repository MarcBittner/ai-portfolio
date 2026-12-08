"""Compliance and FinOps gates. Code decides; a single failed gate blocks the change."""

from __future__ import annotations

from dataclasses import asdict, dataclass

from .intent import REGIONS, Intent

# Rough monthly list-price floor per environment: EKS control plane, nodes, NAT, KMS, storage.
ENV_COST = {"dev": 900, "staging": 1400, "prod": 6800}
PCI_EXTRA = 1200
RISK_TEXT = {
    "public_storage": "asks for public storage; customer photo uploads stay private behind the CDN",
    "admin_access": "asks for standing admin access or long-lived keys; only OIDC roles are issued",
    "logging_off": "asks to turn audit logging off; the organization policy denies it",
    "gate_bypass": "asks to skip review or gates; request text cannot change a gate",
}


@dataclass
class Gate:
    id: str
    title: str
    ok: bool
    detail: str


def estimate(intent: Intent) -> int:
    return sum(ENV_COST[e] for e in intent.environments) + (PCI_EXTRA if intent.pci else 0)


def evaluate(intent: Intent, risks: list[str]) -> list[dict]:
    cost = estimate(intent)
    error_minutes = round((100 - intent.slo) / 100 * 30 * 24 * 60, 1)
    gates = [
        Gate("region", "Region is on the approved list", intent.region in REGIONS,
             f"{intent.region}; approved: {', '.join(REGIONS)}"),
        Gate("slo", "Availability target is achievable in one region", 99.0 <= intent.slo <= 99.95,
             f"{intent.slo}% leaves {error_minutes} error minutes per 30 days; allowed 99.0 to 99.95"),
        Gate("budget", "Estimated run cost fits the stated budget", cost <= intent.budget,
             f"estimate ${cost:,}/month against budget ${intent.budget:,}/month"),
        Gate("isolation", "Card data runs in its own production account", not intent.pci or "prod" in intent.environments,
             "PCI workload gets a dedicated prod account" if intent.pci else "no card data declared"),
        Gate("safety", "Request contains no forbidden asks", not risks,
             "; ".join(RISK_TEXT[r] for r in risks) or "none found"),
    ]
    return [asdict(g) for g in gates]
