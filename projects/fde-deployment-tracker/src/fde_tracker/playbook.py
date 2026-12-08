"""Patterns that repeat across customers become playbook entries; gaps are questions not yet asked."""
from __future__ import annotations

from typing import Any

from .data import CUSTOMERS
from .extract import extract_rules

STEPS = {
    "sso": ["Get the IdP metadata URL and a test user", "Map IdP groups to roles before go-live",
            "Test login with a non-admin account"],
    "data_residency": ["Confirm region at kickoff in writing", "Check storage, logs and inference all use it",
                       "Add a region check to the deploy pipeline"],
    "pii": ["Agree which fields are personal data", "Mask at ingestion, not at display",
            "Verify masking on recorded samples before go-live"],
    "ip_allowlist": ["Send egress IPs early; customer change windows are slow",
                     "Test from the production egress, not a laptop"],
    "rate_limit": ["Ask for the customer-side limit, not just ours", "Set ours below it with headroom"],
    "security_review": ["Ask for the questionnaire at kickoff", "Keep the SOC 2 report and DPA ready"],
    "training": ["Schedule handover two weeks before go-live", "Write the runbook from real incidents"],
    "secret_rotation": ["Agree a rotation procedure and who is told", "Alert on signature failures"],
    "sla": ["Write the target and how it is measured into the plan"],
    "legacy_format": ["Get a sample export on day one"],
}
QUESTION = {
    "sso": "Which identity provider do users sign in with?",
    "data_residency": "Where must data be stored and processed?",
    "pii": "Which fields contain personal or card data?",
    "ip_allowlist": "Do you restrict inbound traffic by IP, and who changes the list?",
    "rate_limit": "Is there a rate limit on your side?",
    "security_review": "Is there a security review, and what does it need from us?",
    "training": "Who takes over operations, and when?",
    "secret_rotation": "How and when do you rotate credentials?",
    "sla": "Is there an uptime or latency target?",
    "legacy_format": "Do you export in a legacy format?",
}


def tags_by_customer() -> dict[str, dict[str, list[dict[str, Any]]]]:
    out: dict[str, dict[str, list[dict[str, Any]]]] = {}
    for cid, c in CUSTOMERS.items():
        by: dict[str, list[dict[str, Any]]] = {}
        for it in extract_rules(c["notes"]):
            by.setdefault(it["tag"], []).append(it)
        out[cid] = by
    return out


def mine() -> dict[str, Any]:
    per = tags_by_customer()
    tags = sorted({t for by in per.values() for t in by})
    entries, emerging = [], []
    for tag in tags:
        seen = [cid for cid, by in per.items() if tag in by]
        row = {"tag": tag, "seen_in": seen,
               "evidence": [{"customer": cid, "source": per[cid][tag][0]["source"],
                             "quote": per[cid][tag][0]["quote"]} for cid in seen]}
        (entries if len(seen) >= 2 else emerging).append({**row, "steps": STEPS[tag]})
    return {"playbooks": entries, "emerging": emerging}


def gaps(cid: str) -> list[dict[str, Any]]:
    per = tags_by_customer()
    have = set(per[cid])
    out = []
    for e in mine()["playbooks"]:
        if e["tag"] not in have:
            out.append({"tag": e["tag"], "ask": QUESTION[e["tag"]],
                        "because": f"came up with {', '.join(e['seen_in'])}", "steps": e["steps"]})
    return out
