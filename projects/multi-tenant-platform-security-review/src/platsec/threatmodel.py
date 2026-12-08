"""Threat model generated from the service inventory by fixed rules, then linked to verified findings
that name one of the service's assets (or belong to a platform-wide class).
The model never decides which threats exist or whether one is confirmed; it only narrates the result."""
from __future__ import annotations

from platsec.kb import SEV_ORDER

RULES = (
    ("T1", "Elevation of privilege", "Tenant code escapes its container", lambda s: s["untrusted_code"],
     ("workload", "host")),
    ("T2", "Information disclosure", "Cross-tenant data read", lambda s: s["tenant_data"],
     ("isolation", "network", "rbac")),
    ("T3", "Information disclosure", "Credential theft from config and stale keys", lambda s: bool(s["secrets"]),
     ("secrets", "rotation")),
    ("T4", "Tampering", "Vulnerable or tampered image reaches the fleet", lambda s: s["image"] != "-",
     ("vuln", "supplychain", "ci")),
    ("T5", "Elevation of privilege", "Step from a tenant workload to a platform role", lambda s: s["untrusted_code"] or s["public"],
     ("iam", "rbac")),
    ("T6", "Repudiation", "Attack goes unnoticed", lambda s: s["public"] or s["untrusted_code"], ("detection",)),
)


PLATFORM_WIDE = {"iam", "rbac", "ci", "detection"}


def _relates(finding: dict, svc: dict) -> bool:
    if finding["cls"] in PLATFORM_WIDE:
        return True
    text = finding["path"] + " " + finding["title"]
    return any(a in text for a in svc["assets"])


def build(inventory: list[dict], reported: list[dict]) -> list[dict]:
    out = []
    for svc in inventory:
        for tid, stride, title, applies, classes in RULES:
            if not applies(svc):
                continue
            hits = [f for f in reported if f["cls"] in classes and _relates(f, svc)]
            hits.sort(key=lambda f: SEV_ORDER[f["severity"]])
            out.append({"id": f"{tid}/{svc['name']}", "service": svc["name"], "namespace": svc["ns"], "stride": stride,
                        "title": title, "classes": list(classes), "confirmed_by": [f["id"] for f in hits],
                        "top_severity": hits[0]["severity"] if hits else "none"})
    out.sort(key=lambda t: (SEV_ORDER.get(t["top_severity"], 9), t["id"]))
    return out
