"""Optional model wording for the coaching message. The decision never waits on it."""

from __future__ import annotations

import re

from . import llm

SYSTEM = ("You write one short, friendly coaching note (max 35 words) shown to an employee "
          "at the moment they send data to an AI tool. No blame, no jargon.")


def validate(text: str, app_name: str, forbidden: list[str]) -> bool:
    words = len(text.split())
    if not 5 <= words <= 45:
        return False
    low = text.lower()
    if "[" in text or low.startswith(("hi ", "dear ", "hello")) or "regards" in low:
        return False
    if any(f and f.lower() in low for f in forbidden):
        return False
    return not re.search(r"\d{3}-\d{2}-\d{4}|AKIA|PRIVATE KEY", text)


def polish(decision: dict, app_name: str, forbidden: list[str], visitor: str = "") -> dict:
    base = decision["coach"]
    if not base:
        return {"text": "", "source": "none"}
    prompt = (f"Tool: {app_name}. Action: {decision['decision']}. Reason: {decision['reason']}. "
              f"Say this in your own words: {base}")
    try:
        reply = llm.chat(SYSTEM, prompt, visitor, max_tokens=60)
    except llm.LimitReached:
        return {"text": base, "source": "scripted text (model busy or rate limit reached)"}
    if reply is None:
        return {"text": base, "source": "scripted text (no model answered)"}
    if not validate(reply.text, app_name, forbidden):
        return {"text": base, "source": llm.source_label(reply, used_fallback=True)}
    return {"text": reply.text, "source": llm.source_label(reply)}
