"""Plain-language text for a customer. Code owns the facts; a model reply is kept only if every
figure in it appears in the facts it was given."""

from __future__ import annotations

import re
from typing import Any

from . import llm

DIAG_SYSTEM = (
    "You are a delivery engineer writing to a government customer's project lead. In at most 4 short "
    "sentences explain what is failing in their credential issuance, in the order given, and what "
    "single change comes first. Use only the facts and figures given. No new numbers."
)
PLAN_SYSTEM = (
    "You are a delivery engineer writing a short project note to a government customer. In at most 4 "
    "short sentences: how long the work takes, which workstream is longest, and the biggest risk. "
    "Use only the facts and figures given. No new numbers."
)
_NUM = re.compile(r"\d[\d,]*\.?\d*")


def numbers(text: str) -> set[str]:
    return {m.rstrip(".,").replace(",", "") for m in _NUM.findall(text)}


def valid(text: str, allowed: set[str]) -> bool:
    nums = {n for n in numbers(text) if len(n.replace(".", "")) >= 2}
    return bool(text.strip()) and nums <= allowed


def diagnosis_facts(causes: list[dict[str, Any]]) -> str:
    if not causes:
        return "No failing checks: the issuance flow passed every rule."
    lines = [f"{i}. {c['cause']} ({c['count']} finding(s)). {c['note']} Fix: {c['plain']}".strip()
             for i, c in enumerate(causes, 1)]
    return "\n".join(lines)


def plan_facts(p: dict[str, Any]) -> str:
    ws = ", ".join(f"{w['workstream']} {w['weeks']} weeks" for w in p["workstreams"])
    top = p["risks"][0]["risk"] if p["risks"] else "none found"
    longest = max(p["workstreams"], key=lambda w: w["weeks"], default=None)
    lg = f" Longest workstream: {longest['workstream']} ({longest['weeks']} weeks)." if longest else ""
    return (f"The plan takes {p['total_weeks']} weeks in {len(p['workstreams'])} workstreams: {ws}."
            f"{lg} Biggest risk: {top}.")


def _ask(system: str, facts: str, use_llm: bool, visitor: str) -> dict[str, str]:
    if not use_llm or not llm.enabled():
        return {"text": facts, "source": llm.source_label(None)}
    try:
        reply = llm.chat(system, facts, visitor, 110)
    except llm.LimitReached:
        return {"text": facts, "source": "offline rules (free model limit reached)"}
    if reply and valid(reply.text, numbers(facts)):
        return {"text": reply.text, "source": llm.source_label(reply)}
    return {"text": facts, "source": llm.source_label(reply, used_fallback=reply is not None)}


def explain_diagnosis(causes: list[dict[str, Any]], use_llm: bool, visitor: str = "") -> dict[str, str]:
    facts = diagnosis_facts(causes)
    return _ask(DIAG_SYSTEM, facts, use_llm and bool(causes), visitor)


def explain_plan(p: dict[str, Any], use_llm: bool, visitor: str = "") -> dict[str, str]:
    return _ask(PLAN_SYSTEM, plan_facts(p), use_llm, visitor)
