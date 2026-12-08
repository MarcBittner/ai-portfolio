"""Model-written incident brief and review draft, accepted only if grounded in the alert evidence."""

from __future__ import annotations

import re
from typing import Any

from . import llm

SYSTEM = (
    "You are the on-call SRE lead. Use only the evidence. Write exactly two lines. "
    "'Likely cause:' is a full sentence saying what happened and to which item in the shared "
    "cause alerts, using its exact name. 'Next actions:' is a full sentence saying what to do "
    "first. End each line with the evidence ids it relies on, in square brackets. "
    "Do not state any number that is not in the evidence. Under 60 words."
)
NUMBER = re.compile(r"(?<![\w.-])\d+(?:\.\d+)?")


CAUSES = ("domain_down", "correlated_batch", "placement_violation")


def evidence(alerts: list[dict[str, Any]]) -> str:
    lines = [f"{a['id']} ({a['severity']}) {a['summary']}. Playbook: {a['action']}"
             for a in alerts[:6]]
    causes = [a["id"] for a in alerts[:6] if a["kind"] in CAUSES]
    if causes:
        lines.append("Shared causes found by the monitoring rules: " + ", ".join(causes))
    return "\n".join(lines)


def tidy(text: str) -> str:
    """Small models split decimals ("3. 6x") and run both lines together."""
    text = re.sub(r"(\d)\. (\d)", r"\1.\2", text)
    text = re.sub(r"(?<=: )E\d+(?: \((?:page|ticket)\))?(?:,| -)? ", "", text)
    return re.sub(r"\n\s*\n", "\n", re.sub(r"\s*(?=Next actions\s*:)", "\n", text)).strip()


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
    for label in ("Likely cause", "Next actions"):
        line = re.search(rf"^\W*{label}\W*:(.*)$", text, re.M | re.I)
        if not line:
            problems.append(f"missing '{label}' line")
        elif len(re.findall(r"[A-Za-z]{2,}", line[1])) < 4:
            problems.append(f"'{label}' line has no sentence")
        elif not re.search(r"E\d+", line[1]):
            problems.append(f"'{label}' line cites no evidence")
    cause = re.search(r"^\W*Likely cause\W*:(.*)$", text, re.M | re.I)
    shared = [a for a in alerts[:6] if a["kind"] in CAUSES]
    if cause and shared and not any(
            a["id"] in re.findall(r"E\d+", cause[1]) and a["subject"].lower() in cause[1].lower()
            for a in shared):
        problems.append("'Likely cause' does not name what the cited cause alert found")
    return problems


def impact_line(alerts: list[dict[str, Any]]) -> str:
    """Written by code: which vaults are exposed is not left to a model."""
    pages = [a for a in alerts if a["severity"] == "page"]
    return (f"Impact: {'; '.join(a['summary'] for a in pages)} "
            f"[{', '.join(a['id'] for a in pages)}]")


def rules_brief(alerts: list[dict[str, Any]]) -> str:
    pages = [a for a in alerts if a["severity"] == "page"]
    cause = next((a for a in alerts if a["kind"] in CAUSES), pages[0])
    return (f"Likely cause: {cause['summary']} [{cause['id']}]\n"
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
    if reply:
        reply.text = tidy(reply.text)
    rejected = validate(reply.text, alerts) if reply else []
    if reply and not rejected:
        text, source = reply.text, llm.source_label(reply)
    else:
        text = rules_brief(alerts)
        source = ("offline rules (hourly model limit reached)" if limited else
                  llm.source_label(reply, bool(rejected)) if use_llm else "offline rules")
    return {"declared": True, "text": impact_line(alerts) + "\n" + text.strip(), "source": source, "rejected": rejected,
            "model_text": reply.text if reply and rejected else None,
            "review": review_draft(alerts)}
