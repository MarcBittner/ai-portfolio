"""Customer profile to workflow map, plan, risks and escalations. Code builds it; the model words the note."""
from __future__ import annotations

import re
from typing import Any

from . import llm

FLOWS = {
    "hosted": [
        ("ATS", "POST /candidates", "candidate record created with external id"),
        ("ATS", "POST /invitations", "candidate receives the hosted link and completes consent and data entry"),
        ("Platform", "report ordered", "webhooks report.created, report.processing, report.completed"),
        ("ATS", "webhook receiver", "verify signature, de-duplicate on event id, update ATS status"),
        ("ATS", "GET /reports/{id}", "fetch the final result when the completed event arrives"),
    ],
    "embedded": [
        ("Candidate portal", "consent + data entry", "customer collects and stores personal data itself"),
        ("Backend", "POST /candidates", "payload built from portal data, validated before sending"),
        ("Backend", "POST /reports", "package chosen from job profile"),
        ("Platform", "webhooks", "signed events to the customer endpoint with retries"),
        ("Payroll", "start-date task", "created once per completed report; adverse results go to a compliance queue"),
    ],
    "hcm": [
        ("HCM", "pre-hire worker created", "nested worker record is the source of truth"),
        ("Connector", "field mapping", "worker record to candidate payload; job profile to package"),
        ("Connector", "POST /candidates + /reports", "rejections written back to the HCM as tasks"),
        ("Platform", "webhooks", "signed status events"),
        ("HCM", "result write-back", "status and result stored on the worker"),
    ],
}
PHASES = [
    ("Technical kickoff", "Solutions Architect", "workflow map agreed, sandbox keys issued"),
    ("Build in sandbox", "Customer engineering", "candidate and report calls succeed; webhook receiver verifies signatures"),
    ("Failure testing", "Solutions Architect", "stale secret, slow receiver and late retry cases all handled"),
    ("Data validation", "Solutions Architect", "sample payloads and queries reconcile with the platform"),
    ("Go-live", "Customer Success + Solutions Architect", "production keys, monitoring, first 50 orders watched"),
    ("Hypercare", "Support Engineering", "two weeks of delivery-rate review, runbook handed over"),
]
RISK_RULES = [
    (r"peak|monday|morning", "Peak load", "Batch submissions and use one idempotency key per candidate.", False),
    (r"exactly once|once", "Duplicate side effects", "Receiver must de-duplicate on the event id.", False),
    (r"within minutes|show the final status", "Status latency", "Alert when completed events lag more than 5 minutes.", False),
    (r"personal data|collect consent", "Personal data handling", "Do not log payloads; encrypt in transit and at rest.", False),
    (r"custom job profiles|do not match", "Non-standard mapping", "Escalate: a senior architect confirms the package mapping.", True),
    (r"adverse", "Adverse-result routing", "Test the compliance queue path with a consider result.", False),
]


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]


def build_plan(c: dict[str, Any]) -> dict[str, Any]:
    risks = []
    for pat, title, action, escalate in RISK_RULES:
        for s in _sentences(c["notes"]):
            if re.search(pat, s, re.I):
                risks.append({"title": title, "quote": s, "action": action, "escalate": escalate})
                break
    if c["volume"] >= 20000:
        risks.append({"title": "High volume", "quote": f"{c['volume']:,} candidates a month",
                      "action": "Agree rate limits and a retry budget before go-live.", "escalate": False})
    return {
        "customer": c["name"], "flow": c["flow"], "volume": c["volume"],
        "workflow": [{"step": i + 1, "system": s, "call": call, "data": d} for i, (s, call, d) in enumerate(FLOWS[c["flow"]])],
        "phases": [{"phase": p, "owner": o, "exit": e} for p, o, e in PHASES],
        "risks": risks,
        "escalations": [r for r in risks if r["escalate"]],
    }


def kickoff_note(c: dict[str, Any], plan: dict[str, Any], visitor: str = "", use_llm: bool = False) -> dict[str, str]:
    top = [r["title"].lower() for r in plan["risks"][:2]]
    base = (f"Thanks for the kickoff. We will implement the {c['flow']} flow for {c['name']} in six phases, from "
            f"sandbox build to hypercare. The first things to settle are: {', '.join(top) or 'none yet'}. "
            f"We expect about {c['volume']:,} candidates a month.")
    if not (use_llm and llm.enabled()):
        return {"text": base, "source": llm.source_label(None)}
    reply = llm.chat("Write a three-sentence kickoff follow-up email from a solutions architect. Use only the facts "
                     "given. Mention the flow and the first risks.",
                     f"Customer: {c['name']}. Flow: {c['flow']}. Monthly volume: {c['volume']:,}. First risks: "
                     f"{', '.join(top) or 'none'}.", visitor, 130)
    if reply:
        allowed = set(re.findall(r"\d[\d,]*", base))
        nums = set(re.findall(r"\d[\d,]*", reply.text))
        if nums <= allowed and c["flow"] in reply.text.lower():
            return {"text": reply.text, "source": llm.source_label(reply)}
    return {"text": base, "source": llm.source_label(reply, used_fallback=reply is not None)}
