"""On-call handoff summary. Code owns the facts; a model reply is kept only if every figure in it
appears in the computed facts."""

from __future__ import annotations

import re
from typing import Any

from . import llm

SYSTEM = (
    "You are an on-call site reliability engineer handing an incident to the next shift. Write at most "
    "3 short sentences from the facts: what happened, the likely cause, what to do next. Use only the "
    "figures given, copied exactly. No new numbers."
)
_NUM = re.compile(r"\d[\d,]*\.?\d*")


def numbers(text: str) -> set[str]:
    return {m.rstrip(".,").replace(",", "") for m in _NUM.findall(text)}


def facts(inv: dict[str, Any]) -> str:
    a = inv["alert"]
    lines = [f"Alert {a['name']} fired at {a['at']} in {a['region']}.",
             f"Verdict: {inv['verdict'].replace('_', ' ')}.",
             inv["conclusion"]]
    if inv["recommendations"]:
        r = inv["recommendations"][0]
        lines.append(f"Next: {r['title']} ({r['runbook']}), {'needs approval' if r['mutating'] else 'no production change'}.")
    return "\n".join(lines)


def fallback(inv: dict[str, Any]) -> str:
    a = inv["alert"]
    head = f"{a['name']} fired at {a['at']} in {a['region']}."
    if inv["root_cause"] is None:
        return head + " No hypothesis is confirmed; escalate."
    nxt = ""
    if inv["recommendations"]:
        r = inv["recommendations"][0]
        nxt = f" Next: {r['title']} ({r['runbook']})" + (", pending approval." if r["mutating"] else ", no production change.")
    return f"{head} {inv['conclusion'].split('. ')[0]}.{nxt}"


def summarize(inv: dict[str, Any], use_llm: bool, visitor: str = "") -> dict[str, str]:
    base = fallback(inv)
    if not use_llm or not llm.enabled() or inv["root_cause"] is None:
        return {"text": base, "source": llm.source_label(None)}
    f = facts(inv)
    try:
        reply = llm.chat(SYSTEM, f, visitor, 110)
    except llm.LimitReached:
        return {"text": base, "source": "offline rules (free model limit reached)"}
    if reply and reply.text.strip() and numbers(reply.text) <= numbers(f) | numbers(base):
        return {"text": reply.text, "source": llm.source_label(reply)}
    return {"text": base, "source": llm.source_label(reply, used_fallback=reply is not None)}
