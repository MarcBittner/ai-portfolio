"""Postmortem paragraph. Code writes every fact and number; the model adds one closing sentence, kept only if it has no digits."""

from __future__ import annotations

import re

from . import llm

SYSTEM = ("Write one sentence of at most 25 words saying what to change in monitoring so a failure like this is caught "
          "before customers notice. Do not use any digits.")


def valid(text: str) -> bool:
    t = text.strip()
    return bool(t) and not re.search(r"\d", t) and len(t.split()) <= 40


def brief(scn: dict, a: dict) -> str:
    gap = next((i for i in a["signals"] if i["metric"] == a["earliest_gap"]), None)
    if gap is None:
        return ""
    return (f"Incident: {scn['title']}. The earliest warning was {gap['label']}, which had "
            f"{'no alarm' if gap['status'] == 'blind' else 'an alarm set too loose'}. Alarms in place: gateway errors, database CPU, replica lag.")


def write(facts: str, use_llm: bool, visitor: str = "", words: str = "") -> dict[str, str]:
    base = "What monitoring missed. " + facts
    if not use_llm or not llm.enabled():
        return {"text": base, "source": llm.source_label(None)}
    try:
        reply = llm.chat(SYSTEM, words or facts, visitor, 50)
    except llm.LimitReached:
        return {"text": base, "source": "offline rules (free model limit reached)"}
    if reply and valid(reply.text):
        return {"text": base + " What to change: " + reply.text.strip(), "source": "facts by code; closing sentence by " + llm.source_label(reply)}
    return {"text": base, "source": llm.source_label(reply, used_fallback=reply is not None)}
