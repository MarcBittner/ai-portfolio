"""Model-written incident brief and review draft, accepted only if grounded in the alert evidence."""

from __future__ import annotations

import re
from typing import Any

from . import llm

SYSTEM = (
    "You are the on-call SRE lead. Use only the evidence. Write exactly three lines: "
    "'Impact: ...', 'Likely cause: ...', 'Next actions: ...'. "
    "End every line with the evidence ids it relies on, like [E1]. "
    "Do not state any number that is not in the evidence. Under 90 words."
)
NUMBER = re.compile(r"(?<![\w.-])\d+(?:\.\d+)?")


def evidence(alerts: list[dict[str, Any]]) -> str:
    return "\n".join(f"{a['id']} [{a['severity']}] {a['summary']}. Playbook: {a['action']}"
                     for a in alerts[:6])


def validate(text: str, alerts: list[dict[str, Any]]) -> list[str]:
    problems = []
    ids = {a["id"] for a in alerts[:6]}
    cited = set(re.findall(r"E\d+", text))
    if not cited:
        problems.append("cites no evidence")
    if cited - ids:
        problems.append("cites unknown evidence " + ", ".join(sorted(cited - ids)))
    known = set(NUMBER.findall(evidence(alerts)))
    body = re.sub(r"^\s*\d+[.)]\s|\[[^\]]*\]|E\d+", "", text, flags=re.M)
    invented = [n for n in NUMBER.findall(body) if n not in known]
    if invented:
        problems.append("states numbers not in the evidence: " + ", ".join(sorted(set(invented))))
    for label in ("Impact", "Likely cause", "Next actions"):
        if label.lower() not in text.lower():
            problems.append(f"missing '{label}' line")
    return problems


def rules_brief(alerts: list[dict[str, Any]]) -> str:
    pages = [a for a in alerts if a["severity"] == "page"]
    cause = next((a for a in alerts if a["kind"] in
                  ("domain_down", "correlated_batch", "placement_violation")), pages[0])
    return (f"Impact: {'; '.join(a['summary'] for a in pages[:3])} "
            f"[{', '.join(a['id'] for a in pages[:3])}]\n"
            f"Likely cause: {cause['summary']} [{cause['id']}]\n"
            f"Next actions: {pages[0]['action']} [{pages[0]['id']}]")


def review_draft(alerts: list[dict[str, Any]]) -> dict[str, Any]:
    corrective = [{"action": a["action"], "evidence": a["id"],
                   "owner": "SRE on-call" if a["severity"] == "page" else "SRE planning",
                   "due": "24 hours" if a["severity"] == "page" else "2 weeks"} for a in alerts]
    return {"detection": [f"{a['id']} {a['summary']}" for a in alerts if a["severity"] == "page"],
            "contributing": [f"{a['id']} {a['summary']}" for a in alerts if a["severity"] != "page"],
            "corrective_actions": corrective}


def incident(alerts: list[dict[str, Any]], use_llm: bool, visitor: str) -> dict[str, Any]:
    if not any(a["severity"] == "page" for a in alerts):
        return {"declared": False, "text": "No paging alert: not declaring an incident. "
                "Open items go to the weekly reliability review.",
                "source": "rule (no model call)", "rejected": [], "review": None}
    reply, limited = None, False
    if use_llm:
        try:
            reply = llm.chat(SYSTEM, "Evidence:\n" + evidence(alerts), visitor, max_tokens=200)
        except llm.LimitReached:
            limited = True
    rejected = validate(reply.text, alerts) if reply else []
    if reply and not rejected:
        text, source = reply.text, llm.source_label(reply)
    else:
        text = rules_brief(alerts)
        source = ("offline rules (hourly model limit reached)" if limited else
                  llm.source_label(reply, bool(rejected)) if use_llm else "offline rules")
    return {"declared": True, "text": text, "source": source, "rejected": rejected,
            "model_text": reply.text if reply and rejected else None,
            "review": review_draft(alerts)}
