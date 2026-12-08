"""The model words things; code owns every id, version, number and verdict."""
from __future__ import annotations

from collections.abc import Callable
from typing import Any

from . import llm

SYSTEM = "You are a security platform engineer writing short, factual notes for software engineers. Use only the facts given. Two sentences at most. No invented numbers or versions."


def phrase(prompt: str, template: str, valid: Callable[[str], bool], visitor: str = "") -> dict[str, Any]:
    try:
        reply = llm.chat(SYSTEM, prompt, visitor, max_tokens=140)
    except llm.LimitReached:
        return {"text": template, "source": "offline rules (model busy, try again in a minute)"}
    if reply is None:
        return {"text": template, "source": llm.source_label(None)}
    if not valid(reply.text):
        return {"text": template, "source": llm.source_label(reply, used_fallback=True)}
    return {"text": reply.text, "source": llm.source_label(reply)}
