"""Level-one incident summary: the model writes it, code checks it, a template stands in when it fails."""

from __future__ import annotations

import re

from . import llm
from .triage import CAUSES

SYSTEM = ("You are a level-one incident assistant. Write two short sentences for the on-call engineer. "
          "Use only the facts given. Do not invent numbers. Name the service.")


def facts(t: dict) -> str:
    cause = CAUSES[t["verdict"]][0] if t["verdict"] in CAUSES else "not proven"
    proof = "; ".join(e["text"] for e in t["evidence"] if t["causes"] and e["id"] in t["causes"][0]["evidence"])
    lines = [f"Service: {t['service']}", f"Problem: {t['title']}", f"Severity: {t['severity']}",
             f"Probable cause: {cause}", f"p99 latency: {t['latency']['p99']} ms", f"Error rate: {t['error_rate']:.0%}"]
    if proof and t["verdict"] in CAUSES:
        lines.append(f"Evidence: {proof}")
    return "\n".join(lines)


def template(t: dict) -> str:
    if t["action"] == "none":
        return f"{t['service']}: a short spike that did not spend enough error budget to page. No action needed."
    cause = f"Probable cause: {CAUSES[t['verdict']][0]}." if t["verdict"] in CAUSES else "The cause is not proven; check both leading candidates."
    return f"{t['severity']} on {t['service']}: p99 {t['latency']['p99']} ms, error rate {t['error_rate']:.0%}. {cause}"


def numbers(text: str) -> set[str]:
    return {n.replace(",", "") for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text)}


def check(text: str, t: dict, given: str) -> str:
    """Empty string when the draft passes, otherwise the reason it was rejected."""
    if t["service"] not in text.lower():
        return "it did not name the service"
    allowed = numbers(given) | {"1", "2", "3", "99", "50", "95"}
    extra = sorted(numbers(text) - allowed)
    if extra:
        return f"it stated a number it was not given ({', '.join(extra[:3])})"
    for key, (name, _, _) in CAUSES.items():
        if key != t["verdict"] and name.lower() in text.lower():
            return "it named a different cause"
    return ""


def summarise(t: dict, visitor: str = "") -> dict:
    given = facts(t)
    try:
        answer = llm.chat(SYSTEM, given, visitor=visitor, max_tokens=90, timeout=25)
    except llm.LLMUnavailable as exc:
        return {"text": template(t), "source": "template", "note": f"Model unavailable ({exc}). Written by rules."}
    text = answer.text.strip()
    reason = check(text, t, given)
    if reason:
        return {"text": template(t), "source": "template", "note": f"The model's draft was rejected because {reason}. Written by rules."}
    return {"text": text, "source": "model", "note": f"Written by {answer.label or answer.tier} ({answer.tier} tier) and passed the checks."}
