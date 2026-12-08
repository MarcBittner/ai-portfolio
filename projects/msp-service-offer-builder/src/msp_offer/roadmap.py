"""Turns a release roadmap into adoption recommendations for one partner. Matching is by feature tag
against the partner's open gaps (code); the model only phrases each recommendation."""
from __future__ import annotations

ROADMAP = [
    {"id": "R1", "title": "Scheduled restore-test automation", "tags": ["restore_test"],
     "summary": "Runs a restore into a sandbox on a schedule and produces a signed evidence report."},
    {"id": "R2", "title": "Immutable snapshot retention locks", "tags": ["immutable"],
     "summary": "Retention locks that block deletion before the policy date, even for admins."},
    {"id": "R3", "title": "Regional data residency pinning", "tags": ["sovereign_region"],
     "summary": "Pins backup data and metadata to a chosen region and logs any attempt to leave it."},
    {"id": "R4", "title": "Clean-room recovery environment", "tags": ["isolated_recovery"],
     "summary": "Spins up an isolated network to scan and recover from a suspect backup."},
    {"id": "R5", "title": "Usage-based billing export", "tags": ["billing"],
     "summary": "Per-tenant usage records for metered invoicing."},
]

PARTNERS = [
    {"id": "northwind", "name": "Partner A", "tier": "Silver", "gaps": ["isolated_recovery", "sovereign_region"],
     "needs": ["billing"], "customers": 42},
    {"id": "contoso", "name": "Partner B", "tier": "Bronze", "gaps": ["immutable", "restore_test"],
     "needs": [], "customers": 15},
    {"id": "fabrikam", "name": "Partner C", "tier": "Gold", "gaps": [], "needs": ["billing"], "customers": 120},
]


def recommend(partner_id: str) -> dict | None:
    p = next((x for x in PARTNERS if x["id"] == partner_id), None)
    if not p:
        return None
    wants = set(p["gaps"]) | set(p["needs"])
    recs = []
    for r in ROADMAP:
        hit = sorted(wants & set(r["tags"]))
        if hit:
            recs.append({**r, "closes": hit, "reach": p["customers"]})
    return {"partner": p, "recommendations": recs, "skipped": [r["id"] for r in ROADMAP if not set(r["tags"]) & wants]}
