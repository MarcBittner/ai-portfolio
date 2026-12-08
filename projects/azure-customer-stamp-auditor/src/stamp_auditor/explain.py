"""Reviewer-facing evidence text. Code owns the facts; a model reply is kept only if every figure in it is in the facts."""

from __future__ import annotations

import re
from typing import Any

from . import llm

AUDIENCES = {
    "security": "an enterprise security reviewer who needs the control, the evidence and the remediation",
    "architect": "a client architect weighing the design trade-off",
    "lead": "a platform lead briefing the on-call engineers on what to fix first",
}
SYSTEM = ("You write at most 3 short sentences for {who}. Use only the facts given and copy every number exactly. "
          "Add no new numbers, services or claims.")
_NUM = re.compile(r"\d[\d,]*\.?\d*")


def numbers(text: str) -> set[str]:
    return {m.rstrip(".,").replace(",", "") for m in _NUM.findall(text)}


def valid(text: str, facts: str) -> bool:
    return bool(text.strip()) and {n for n in numbers(text) if len(n.replace(".", "")) >= 2} <= numbers(facts)


def facts_of(item: dict[str, Any]) -> str:
    if "rto_min" in item:
        return (f"Failover drill for {item['customer']} from {item['from']} to {item['to']}: recovery time {item['rto_min']} min "
                f"against a target of {item['rto_target_min']} min; data loss window {item['rpo_min']} min against {item['rpo_target_min']} min; "
                f"verdict {item['verdict']}.")
    return f"{item['customer']}: {item['title']}. {item['why']} Fix: {item['fix']}. Control: {item['control']}."


def fallback_text(item: dict[str, Any], audience: str) -> str:
    base = facts_of(item)
    return {"security": f"Evidence for the assessment. {base}",
            "architect": f"{base} The fix is made in the stamp module so every customer gets it.",
            "lead": f"Fix first if high. {base}"}[audience]


def explain(item: dict[str, Any], audience: str, use_llm: bool, visitor: str = "") -> dict[str, str]:
    audience = audience if audience in AUDIENCES else "security"
    fb, facts = fallback_text(item, audience), facts_of(item)
    if not use_llm or not llm.enabled():
        return {"text": fb, "source": llm.source_label(None), "audience": audience}
    try:
        reply = llm.chat(SYSTEM.format(who=AUDIENCES[audience]), facts, visitor, 110)
    except llm.LimitReached:
        return {"text": fb, "source": "offline rules (free model limit reached)", "audience": audience}
    if reply and valid(reply.text, facts):
        return {"text": reply.text, "source": llm.source_label(reply), "audience": audience}
    return {"text": fb, "source": llm.source_label(reply, used_fallback=reply is not None), "audience": audience}
