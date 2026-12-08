"""Postmortem paragraph. Code owns the numbers; a model reply is kept only if every figure in it is in the facts."""

from __future__ import annotations

import re

from . import llm

SYSTEM = ("You write at most 2 short sentences for a postmortem: what the monitoring missed and what changes. "
          "Use only the facts given and copy every number exactly. Add no new numbers, services or claims.")
_NUM = re.compile(r"\d[\d,]*\.?\d*")


def numbers(text: str) -> set[str]:
    return {m.rstrip(".,").replace(",", "") for m in _NUM.findall(text)}


def valid(text: str, facts: str) -> bool:
    return bool(text.strip()) and {n for n in numbers(text) if len(n.replace(".", "")) >= 2} <= numbers(facts)


def write(facts: str, use_llm: bool, visitor: str = "") -> dict[str, str]:
    fb = "What monitoring missed. " + facts
    if not use_llm or not llm.enabled():
        return {"text": fb, "source": llm.source_label(None)}
    try:
        reply = llm.chat(SYSTEM, facts, visitor, 60)
    except llm.LimitReached:
        return {"text": fb, "source": "offline rules (free model limit reached)"}
    if reply and valid(reply.text, facts):
        return {"text": reply.text, "source": llm.source_label(reply)}
    return {"text": fb, "source": llm.source_label(reply, used_fallback=reply is not None)}
