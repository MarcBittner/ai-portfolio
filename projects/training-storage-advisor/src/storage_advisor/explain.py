"""LLM explanation of a recommendation. Code owns the numbers: a reply is kept only if every
figure in it appears in the computed facts."""

from __future__ import annotations

import re
from typing import Any

from . import llm

SYSTEM = (
    "You are a storage engineer briefing a colleague on one proposed change to an AI training "
    "cluster. Write at most 3 short sentences: why the change, what it costs, what could go "
    "wrong. Use only the figures given, copied exactly. No new numbers."
)
_NUM = re.compile(r"\d[\d,]*\.?\d*")


def numbers(text: str) -> set[str]:
    return {m.rstrip(".,").replace(",", "") for m in _NUM.findall(text)}


def allowed_numbers(rec: dict[str, Any]) -> set[str]:
    src = " ".join([rec["rationale"], *rec["diff"], *(c["detail"] for c in rec["blast"]["checks"])])
    return numbers(src)


def prompt(rec: dict[str, Any]) -> str:
    lines = [f"Change: {rec['title']}", f"Facts: {rec['rationale']}"]
    lines += [f"Check {'ok' if c['ok'] else 'FAILED'}: {c['detail']}" for c in rec["blast"]["checks"]]
    lines.append(f"Migration time: {rec['blast']['migration_hours']:g} hours")
    return "\n".join(lines)


def valid(text: str, allowed: set[str]) -> bool:
    nums = {n for n in numbers(text) if len(n.replace(".", "")) >= 2}
    return bool(text.strip()) and nums <= allowed and bool(nums)


def explain(rec: dict[str, Any], use_llm: bool, visitor: str = "") -> dict[str, str]:
    fallback = rec["rationale"]
    if not use_llm or not llm.enabled():
        return {"text": fallback, "source": llm.source_label(None)}
    try:
        reply = llm.chat(SYSTEM, prompt(rec), visitor, 160)
    except llm.LimitReached:
        return {"text": fallback, "source": "offline rules (free model limit reached)"}
    if reply and valid(reply.text, allowed_numbers(rec)):
        return {"text": reply.text, "source": llm.source_label(reply)}
    return {"text": fallback, "source": llm.source_label(reply, used_fallback=reply is not None)}
