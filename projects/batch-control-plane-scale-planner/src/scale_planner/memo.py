"""Decision memo: the model words it, code rejects any number it did not compute."""

from __future__ import annotations

import re

from . import llm

SYSTEM = (
    "Write a decision memo for engineering leadership in at most 3 short sentences. "
    "Use only the facts given. Do not add numbers."
)
NUMBER = re.compile(r"\d+(?:[.,]\d+)*")


def _numbers(text: str) -> set[str]:
    return {n.replace(",", "") for n in NUMBER.findall(text)}


def template(facts: dict) -> str:
    late = f" Late: {', '.join(facts['late'])}." if facts["late"] else " Nothing lands late."
    return (
        f"At {facts['growth']}x load the first limit is {facts['first']}. "
        f"The plan needs {facts['eng_weeks']} engineer-weeks and about ${int(facts['usd']):,} a month."
        + late
    )


def write(facts: dict, use_llm: bool, visitor: str = "") -> dict:
    base = template(facts)
    if not use_llm:
        return {"text": base, "source": "template"}
    try:
        reply = llm.chat(SYSTEM, "Facts: " + base, visitor, max_tokens=120)
    except llm.LimitReached:
        return {"text": base, "source": "template (free model limit reached, try again later)"}
    if reply is None:
        return {"text": base, "source": "template (no model answered)"}
    invented = sorted(_numbers(reply.text) - _numbers(base))
    if invented or not reply.text:
        return {"text": base, "source": "template (model draft rejected)",
                "rejected": reply.text[:400], "invented": invented}
    return {"text": reply.text, "source": llm.source_label(reply)}
