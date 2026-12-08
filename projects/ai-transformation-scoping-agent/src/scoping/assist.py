"""Optional model help. Code owns every number and every route; the model only words the brief
and suggests a label for messages the router abstained on, and a bad answer is discarded."""
from __future__ import annotations

import re
from typing import Any

from . import llm

MAX_ASSIST = 3


def numbers_ok(text: str, facts: str) -> bool:
    allowed = set(re.findall(r"\d+(?:\.\d+)?", facts.replace(",", "")))
    return all(n in allowed for n in re.findall(r"\d+(?:\.\d+)?", text.replace(",", "")))


def brief(facts: str, visitor: str, base: str, must: list[str]) -> dict[str, str]:
    if not llm.enabled():
        return {"text": base, "source": llm.source_label(None)}
    reply = llm.chat("Reply with one sentence and nothing else, in exactly this form: Start with <NAME>, about <HOURS> expected hours a week.\n"
                     "Example: for NAME: onboarding forms. HOURS: 40. reply: Start with onboarding forms, about 40 expected hours a week.",
                     facts, visitor, 60)
    if reply and numbers_ok(reply.text, facts) and all(m in reply.text.lower() for m in must):
        return {"text": reply.text, "source": llm.source_label(reply)}
    return {"text": base, "source": llm.source_label(reply, used_fallback=reply is not None)}


def suggest(classes: list[str], abstained: list[dict[str, Any]], visitor: str) -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    src = llm.source_label(None)
    for item in abstained[:MAX_ASSIST]:
        try:
            reply = llm.chat(f"Classify the message. Reply with exactly one label from: {', '.join(classes)}.",
                             item["text"][:300], visitor, 8)
        except llm.LimitReached:
            return {"rows": rows, "source": "free model limit reached for this visitor", "note": "Come back later or use the offline path."}
        if reply is None:
            continue
        src = llm.source_label(reply)
        label = re.sub(r"[^a-z_]", "", reply.text.lower().split()[0]) if reply.text.split() else ""
        rows.append({"text": item["text"][:140], "truth": item["label"], "suggestion": label if label in classes else None,
                     "accepted": label in classes, "correct": label == item["label"], "raw": reply.text[:40]})
    return {"rows": rows, "source": src,
            "note": "Suggestions go to the person's queue as hints. They are never routed automatically."}
