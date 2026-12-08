"""Plain-language summary. Code owns the facts; a model reply is kept only if every figure in it appears
in the computed facts."""

from __future__ import annotations

import re
from typing import Any

from . import llm

SYSTEM = (
    "You are a site reliability engineer writing one sentence of at most 30 words for the engineers on call. Use only the "
    "facts given and copy every figure exactly. Say what failed, who is affected, and the best next step. "
    "No new numbers."
)
_NUM = re.compile(r"\d[\d,]*\.?\d*")


def numbers(text: str) -> set[str]:
    return {m.rstrip(".,").replace(",", "") for m in _NUM.findall(text)}


def _n(x: float) -> str:
    return f"{x:g}"


def facts(title: str, blast: dict[str, Any], rec: dict[str, Any] | None) -> str:
    lines = [f"Failure: {title}.",
             f"{_n(blast['failed_pct'])}% of requests fail for {_n(blast['duration'])} minutes, {blast['tenants_affected']} of 6 "
             f"tenants are affected, {_n(blast['budget_burn_pct'])}% of the monthly error budget is spent."]
    if rec:
        lines.append(f"Best next step: {rec['title']}, which cuts the error-budget burn from {_n(rec['burn_before_pct'])}% to "
                     f"{_n(rec['burn_after_pct'])}%.")
    return "\n".join(lines)


def summarize(title: str, blast: dict[str, Any], rec: dict[str, Any] | None, use_llm: bool, visitor: str = "") -> dict[str, str]:
    base = facts(title, blast, rec).replace("\n", " ")
    if not use_llm:
        return {"text": base, "source": "offline rules (model not asked)"}
    if not llm.enabled():
        return {"text": base, "source": llm.source_label(None)}
    f = facts(title, blast, rec)
    try:
        reply = llm.chat(SYSTEM, f, visitor, 60)
    except llm.LimitReached:
        return {"text": base, "source": "offline rules (free model limit reached)"}
    if reply and reply.text.strip() and numbers(reply.text) <= numbers(f):
        return {"text": reply.text, "source": llm.source_label(reply)}
    return {"text": base, "source": llm.source_label(reply, used_fallback=reply is not None)}
