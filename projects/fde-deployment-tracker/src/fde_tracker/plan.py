"""Items -> tasks and risks, each with the notes it came from."""
from __future__ import annotations

from typing import Any

from .data import AS_OF
from .extract import extract_rules

TASK = {
    "sso": "Configure SSO (SAML) for the customer's identity provider",
    "data_residency": "Pin storage and inference to the required region",
    "pii": "Mask personal data before storage",
    "ip_allowlist": "Exchange egress IPs and agree the allowlist",
    "rate_limit": "Set the ingestion rate limit",
    "legacy_format": "Build an adapter for the legacy export format",
    "security_review": "Complete the customer security review",
    "training": "Hand over: runbook, on-call and training",
    "secret_rotation": "Confirm the new signing secret is deployed and verified",
    "sla": "Agree and monitor the uptime target",
}
HIGH_IF_REQUIRED = {"data_residency", "pii"}
MEDIUM_IF_REQUIRED = {"sso", "ip_allowlist", "security_review", "legacy_format", "rate_limit", "sla"}


def risks_from(items: list[dict[str, Any]], done: set[str] | None = None) -> list[dict[str, Any]]:
    out = []
    due_seen: set[tuple[str, str]] = set()
    done = done or set()
    for it in items:
        sev = None
        if it["kind"] == "blocker":
            sev, why = "high", "blocked on the customer side"
        elif it["tag"] == "secret_rotation":
            sev, why = "medium", "credentials changed; deliveries may stop verifying"
        elif it["kind"] in ("requirement", "commitment") and it["tag"] in HIGH_IF_REQUIRED:
            sev, why = "high", "compliance-sensitive requirement"
        elif it["kind"] in ("requirement", "commitment") and it["tag"] in MEDIUM_IF_REQUIRED:
            sev, why = "medium", "customer constraint to design around"
        key = (it["source"], it["due"] or "")
        if it["due"] and it["due"] < AS_OF and it["kind"] == "commitment" and it["id"] not in done \
                and key not in due_seen:
            due_seen.add(key)
            out.append({"id": f"{it['id']}:due", "severity": "medium", "text": f"Commitment dated {it['due']}",
                        "why": "check whether it was met", "sources": [it["source"]], "quote": it["quote"],
                        "tag": it["tag"]})
        if sev:
            out.append({"id": it["id"], "severity": sev, "text": TASK[it["tag"]], "why": why,
                        "sources": [it["source"]], "quote": it["quote"], "tag": it["tag"]})
    order = {"high": 0, "medium": 1, "low": 2}
    return sorted(out, key=lambda r: (order[r["severity"]], r["id"]))


def tasks_from(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen: dict[str, dict[str, Any]] = {}
    for it in items:
        if it["kind"] == "context" and it["tag"] != "secret_rotation":
            continue
        t = seen.setdefault(it["tag"], {"tag": it["tag"], "title": TASK[it["tag"]], "owner": it["owner"],
                                        "due": it["due"], "sources": [], "state": "open"})
        t["sources"].append(it["source"])
        if it["kind"] == "commitment":
            t["owner"], t["due"] = it["owner"], it["due"] or t["due"]
        if it["kind"] == "blocker":
            t["state"] = "blocked"
    return sorted(seen.values(), key=lambda t: (t["due"] or "9999", t["tag"]))


def build_plan(customer: dict[str, Any], items: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    items = items if items is not None else extract_rules(customer["notes"])
    done = set(customer["done"])
    tasks = tasks_from(items)
    for t in tasks:
        if any(f"{s}:{t['tag']}" in done for s in t["sources"]):
            t["state"] = "done"
    return {"customer": customer["id"], "as_of": AS_OF, "items": items, "tasks": tasks,
            "risks": risks_from(items, done)}
