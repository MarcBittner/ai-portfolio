"""Shared-channel transcript -> precise problem statement, tasks with owners, risks quoting their source line."""
from __future__ import annotations

import re
from typing import Any

TOPICS: dict[str, tuple[str, str, str]] = {
    "protected_data": (r"patient|privileged|account numbers|never write|must be masked|leave our tenant|never be copied",
                       "high", "Regulated data can leak through a ticket note unless the agent masks it."),
    "approval": (r"approve|approval|wait for a partner|need a person to approve",
                 "high", "Account and mailbox changes need a named human approver before they run."),
    "tenant_change": (r"new entra tenant|merger|migrat|moved to",
                      "high", "An identity-tenant change can silently break every connector registered against the old one."),
    "offboarding": (r"left on|departed|nobody should be able",
                    "high", "A departed user's account must stay unreachable for the agent."),
    "audit": (r"audit trail|examiner",
              "medium", "The customer's examiner expects a complete, tamper-evident audit trail."),
    "mfa": (r"\bmfa\b", "medium", "MFA must stay on for every user the agent acts on."),
    "expectation_gap": (r"isn't doing what|cannot find|can't find",
                        "high", "The customer reports the agent is failing; the cause is not yet known."),
}

TASKS = {
    "protected_data": "Turn on masking for protected names and identifiers in agent output",
    "approval": "Route every account and mailbox change through the approval queue",
    "tenant_change": "Re-register the connector against the customer's current identity tenant",
    "offboarding": "Confirm disabled accounts are refused by the gate",
    "audit": "Export the hash-chained audit log for the customer's examiner",
    "mfa": "Keep MFA enforced for every account the agent acts on",
}


def _sentences(tenant: dict[str, Any]) -> list[dict[str, Any]]:
    out = []
    for m in tenant["transcript"]:
        for s in re.split(r"(?<=[.!?])\s+", m["text"]):
            out.append({"id": m["id"], "who": m["who"], "side": m["side"], "ts": m["ts"], "text": s})
    return out


def sentences_for(tenant: dict[str, Any], topic: str) -> list[dict[str, Any]]:
    return [s for s in _sentences(tenant) if re.search(TOPICS[topic][0], s["text"], re.I)]


def has_topic(tenant: dict[str, Any], topic: str) -> bool:
    return bool(sentences_for(tenant, topic))


def classify(text: str) -> list[str]:
    return [t for t, (rx, _, _) in TOPICS.items() if re.search(rx, text, re.I)]


def analyze(tenant: dict[str, Any]) -> dict[str, Any]:
    risks, tasks = [], []
    for topic, (_, sev, why) in TOPICS.items():
        for s in sentences_for(tenant, topic):
            risks.append({"topic": topic, "severity": sev, "why": why, "quote": s["text"], "sources": [s["id"]]})
            if topic in TASKS:
                tasks.append({"title": TASKS[topic], "owner": "MSP engineer", "sources": [s["id"]]})
    first = next((m for m in tenant["transcript"] if m["side"] == "customer"), tenant["transcript"][0])
    gap = sentences_for(tenant, "expectation_gap")
    msg = next(m for m in tenant["transcript"] if m["id"] == gap[0]["id"]) if gap else first
    statement = f"Customer reports: \"{msg['text']}\"" if gap else f"Customer goal: \"{msg['text']}\""
    seen, uniq = set(), []
    for t in tasks:
        if t["title"] not in seen:
            seen.add(t["title"])
            uniq.append(t)
    return {"statement": statement, "statement_source": msg["id"],
            "tasks": uniq, "risks": sorted(risks, key=lambda r: {"high": 0, "medium": 1}.get(r["severity"], 2))}
