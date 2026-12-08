"""Audience-specific explanations. Code owns the facts; a model reply is kept only if every figure in it
appears in the computed facts."""

from __future__ import annotations

import re
from typing import Any

from . import llm

AUDIENCES = {
    "admin": "a new cloud administrator who will click through the Azure Portal tomorrow",
    "architect": "a solutions architect reviewing design trade-offs",
    "auditor": "a compliance auditor who wants the control and the evidence, without jargon",
}
SYSTEM = ("You explain one Azure finding in at most 3 short sentences for {who}. Use only the facts given and copy "
          "every number exactly. Add no new numbers and do not invent Azure features.")
_NUM = re.compile(r"\d[\d,]*\.?\d*")


def numbers(text: str) -> set[str]:
    return {m.rstrip(".,").replace(",", "") for m in _NUM.findall(text)}


def valid(text: str, facts: str) -> bool:
    nums = {n for n in numbers(text) if len(n.replace(".", "")) >= 2}
    return bool(text.strip()) and nums <= numbers(facts)


def facts_of(item: dict[str, Any]) -> str:
    if "why" in item:
        return f"{item['title']}. {item['why']} Fix: {item['fix']}. Portal: {' > '.join(item['portal'])}."
    if "cause" in item:
        return f"{item['title']}. Cause: {item['cause']} Fix: {item['fix']}"
    return f"{item.get('title', '')}. {item.get('reading', '')}"


def fallback_text(item: dict[str, Any], audience: str) -> str:
    base = facts_of(item)
    return {"admin": f"{base} Open each blade in the order shown and compare the values.",
            "architect": f"{base} The trade-off is stated in the fix: change the template, not the portal, so it stays repeatable.",
            "auditor": f"Control gap and remediation. {base}"}[audience]


def explain(item: dict[str, Any], audience: str, use_llm: bool, visitor: str = "") -> dict[str, str]:
    audience = audience if audience in AUDIENCES else "admin"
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
