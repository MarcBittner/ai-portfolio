"""LLM explanation of a proposed change. Code owns the facts: a reply is kept only if every
figure in it appears in the computed facts."""

from __future__ import annotations

import re
from typing import Any

from . import llm

SYSTEM = (
    "You are a cloud platform engineer briefing a colleague on one proposed change to an AWS landing zone "
    "built with Terraform and AWS Organizations. Write at most 3 short sentences: why the change, what it "
    "costs, what could go wrong. Use only the figures given, copied exactly. No new numbers."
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
    return "\n".join(lines)


def valid(text: str, allowed: set[str], need_number: bool = True) -> bool:
    nums = {n for n in numbers(text) if len(n.replace(".", "")) >= 2}
    return bool(text.strip()) and nums <= allowed and (bool(nums) or not need_number)


def explain(rec: dict[str, Any], use_llm: bool, visitor: str = "") -> dict[str, str]:
    fallback = rec["rationale"]
    if not use_llm or not llm.enabled():
        return {"text": fallback, "source": llm.source_label(None)}
    try:
        reply = llm.chat(SYSTEM, prompt(rec), visitor, 120)
    except llm.LimitReached:
        return {"text": fallback, "source": "offline rules (free model limit reached)"}
    if reply and valid(reply.text, allowed_numbers(rec), need_number=True):
        return {"text": reply.text, "source": llm.source_label(reply)}
    return {"text": fallback, "source": llm.source_label(reply, used_fallback=reply is not None)}
