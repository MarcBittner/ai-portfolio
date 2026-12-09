"""Customer-facing wave briefing. The model rewrites computed facts; a figure it invents or a "do nothing" or numbered step rejects it."""

from __future__ import annotations

import re
from typing import Any

from . import llm

SYSTEM = ("You are a migration engineer briefing the customer's team. In at most 3 plain sentences, say what moves, "
          "when, and what they must do first. Use only the facts given. No new numbers.")


def facts(wave: dict[str, Any], blockers: list[dict[str, str]]) -> str:
    todo = "; ".join(f"{b['host']}: {b['title'].lower()}" for b in blockers)
    first = f"Fix first: {todo}." if todo else "There are no open blockers to fix before this wave."
    return (f"Wave {wave['id']}, weeks {wave['weeks'][0]} to {wave['weeks'][1]}. Hosts: {', '.join(wave['hosts'])}. "
            f"Data to copy: {wave['data_gb']} GB, about {wave['sync_hours']} hours. {first}")


def numbers_ok(text: str, source: str) -> bool:
    def nums(s: str) -> set[str]:
        return {n.replace(",", "") for n in re.findall(r"\d[\d,]*(?:\.\d+)?", s)}

    return nums(text) <= nums(source)


UNGROUNDED = re.compile(r"\b(?:do|fix|change|prepare) nothing\b|\b(?:first|firstly),? nothing\b|\bsteps? \d", re.I)


def write(wave: dict[str, Any], blockers: list[dict[str, str]], use_llm: bool, visitor: str) -> dict[str, str]:
    f = facts(wave, blockers)
    if not use_llm:
        return {"text": f, "source": "offline rules"}
    try:
        reply = llm.chat(SYSTEM, f, visitor, max_tokens=130)
    except llm.LimitReached:
        return {"text": f, "source": "offline rules (free model limit reached)"}
    if reply is None:
        return {"text": f, "source": llm.source_label(None)}
    if not numbers_ok(reply.text, f) or UNGROUNDED.search(reply.text):
        return {"text": f, "source": llm.source_label(reply, used_fallback=True)}
    return {"text": reply.text, "source": llm.source_label(reply)}
