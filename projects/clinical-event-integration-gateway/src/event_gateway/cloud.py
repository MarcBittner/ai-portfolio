"""Deployment planner: turns a workload profile into a cloud shape with networking, security and monthly cost.

Prices are round illustrative list prices (USD, 2026), not a quote; the point is the trade-off and its reasons.
"""
from __future__ import annotations

import math

CLOUDS = {
    "gcp": {"label": "GCP", "compute": "Cloud Run (min 1 instance)", "vcpu_hr": 0.0648, "egress_gb": 0.12, "queue_m": 0.40, "lb_month": 18.0,
            "private": "Private Service Connect + VPC connector", "kms": "Cloud KMS (CMEK)", "waf": "Cloud Armor", "baa": "BAA covers Cloud Run, Pub/Sub, Cloud SQL"},
    "aws": {"label": "AWS", "compute": "ECS Fargate behind an ALB", "vcpu_hr": 0.0405, "egress_gb": 0.09, "queue_m": 0.40, "lb_month": 22.0,
            "private": "PrivateLink + private subnets with NAT", "kms": "AWS KMS (CMK)", "waf": "AWS WAF", "baa": "BAA covers Fargate, SQS, RDS"},
    "azure": {"label": "Azure", "compute": "Container Apps (min 1 replica)", "vcpu_hr": 0.0720, "egress_gb": 0.087, "queue_m": 0.05, "lb_month": 20.0,
              "private": "Private Endpoint + VNet integration", "kms": "Key Vault (CMK)", "waf": "Front Door WAF", "baa": "BAA covers Container Apps, Service Bus, SQL"},
}
NAT_MONTH = 33.0


def plan(cloud: str, events_per_sec: float, p95_budget_ms: int, phi: bool, regions: int, kb_per_event: float = 4.0) -> dict:
    c = CLOUDS[cloud]
    per_instance = 120.0
    vcpu = 0.5
    instances = max(2 if regions > 1 or p95_budget_ms < 300 else 1, math.ceil(events_per_sec / per_instance))
    hours = 730
    compute = instances * vcpu * c["vcpu_hr"] * 3600 * hours / 3600 * regions
    monthly_events_m = events_per_sec * 3600 * hours / 1e6
    queue = monthly_events_m * c["queue_m"]
    egress_gb = monthly_events_m * 1e6 * kb_per_event / 1e6
    egress = egress_gb * c["egress_gb"] * 0.5
    lb = c["lb_month"] * regions
    nat = NAT_MONTH * regions if (phi and cloud == "aws") else 0.0
    security = (12.0 + 8.0 * regions) if phi else 0.0
    total = compute + queue + egress + lb + nat + security
    notes = []
    if phi:
        notes += [f"PHI in flight: {c['private']} so the CRM link never crosses the public internet",
                  f"{c['kms']} for the payload store, rotated yearly; {c['baa']}",
                  "mTLS to the CRM, JWT with 5 minute expiry for callers, payloads redacted in logs"]
    else:
        notes.append("No PHI: TLS and signed webhooks are enough; skip private networking and save the fixed cost")
    notes.append(f"{c['waf']} in front, rate limit per tenant")
    notes.append(f"{instances} instance(s) per region: {'two so a rolling deploy never drops to zero' if instances >= 2 else 'one is enough at this rate'}")
    if regions > 1:
        notes.append("Active-active regions: the idempotency store is regional, so a retry that crosses regions needs the event id as the key")
    if p95_budget_ms < 300:
        notes.append("Tight p95: keep a warm minimum instance and put the retry queue in the same region as the CRM")
    return {
        "cloud": c["label"], "compute": c["compute"], "instances_per_region": instances, "regions": regions,
        "monthly_usd": {"compute": round(compute, 2), "queue": round(queue, 2), "egress": round(egress, 2), "load_balancer": round(lb, 2),
                        "nat": round(nat, 2), "security": round(security, 2), "total": round(total, 2)},
        "notes": notes,
    }


def compare(events_per_sec: float, p95_budget_ms: int, phi: bool, regions: int) -> list[dict]:
    out = [plan(k, events_per_sec, p95_budget_ms, phi, regions) for k in CLOUDS]
    out.sort(key=lambda p: p["monthly_usd"]["total"])
    return out
