"""A synthetic service estate with planted certificate problems."""
from __future__ import annotations

from dataclasses import dataclass

from cryptography import x509

from certdesk import pki

# max certificate lifetime in days, by the data class a service handles
POLICY = {"restricted": 30, "confidential": 90, "internal": 90, "public": 397}
RENEW_BEFORE = 21


@dataclass
class Service:
    name: str
    team: str
    data: str
    cert: x509.Certificate
    key: object
    issuer: pki.Authority
    managed: str
    callers: tuple[str, ...]
    compromised: bool = False

    @property
    def host(self) -> str:
        return f"{self.name}.svc.internal"


# name, team, data class, issuer, days left, lifetime, manager, rsa bits, callers
SPEC = [
    ("ingest-api", "collection", "confidential", "mesh-2024", 5, 90, "manual", 0, ("collector", "parser")),
    ("entity-graph", "graph", "restricted", "mesh-2024", -2, 30, "manual", 0, ("search-api",)),
    ("search-api", "search", "confidential", "mesh-2024", 64, 90, "cert-manager", 0, ("web-edge",)),
    ("report-export", "reporting", "restricted", "mesh-2024", 210, 397, "manual", 0, ("web-edge",)),
    ("customer-vault", "identity", "restricted", "mesh-2024", 19, 30, "cert-manager", 0, ("report-export", "billing")),
    ("billing", "finance", "confidential", "mesh-2024", 55, 90, "cert-manager", 2048, ()),
    ("legacy-feed", "collection", "internal", "mesh-2024", 40, 90, "manual", 1024, ("parser",)),
    ("alerting", "detection", "internal", "mesh-2024", 71, 90, "cert-manager", 0, ("web-edge",)),
    ("parser", "collection", "internal", "mesh-2024", 13, 90, "cert-manager", 0, ("entity-graph",)),
    ("web-edge", "edge", "public", "mesh-2024", 120, 397, "cert-manager", 0, ()),
    ("analyst-notes", "reporting", "confidential", "mesh-2024", 48, 90, "cert-manager", 0, ("web-edge",)),
    ("sandbox-detonator", "malware", "restricted", "mesh-2024", 22, 30, "cert-manager", 0, ("ingest-api",)),
]
REVOKED = "analyst-notes"


@dataclass
class Estate:
    root: pki.Authority
    old: pki.Authority
    new: pki.Authority
    services: dict[str, Service]
    trust_new: bool = False


def build() -> Estate:
    root = pki.authority("Demo Root CA", 3000)
    old = pki.authority("mesh-2024", 45, root)
    new = pki.authority("mesh-2026", 1095, root)
    services = {}
    for name, team, data, _, left, lifetime, managed, bits, callers in SPEC:
        cert, key = pki.leaf(old, f"{name}.svc.internal", left, lifetime, bits)
        services[name] = Service(name, team, data, cert, key, old, managed, callers)
    old.revoked.add(services[REVOKED].cert.serial_number)
    services[REVOKED].compromised = True
    return Estate(root, old, new, services)
