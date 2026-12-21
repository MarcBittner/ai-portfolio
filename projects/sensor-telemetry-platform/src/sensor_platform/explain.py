"""LLM explanation of a platform change or a held release plan. Code owns the facts: a reply is kept
only if every number in it appears in the computed facts."""

from __future__ import annotations

import re
from typing import Any

from . import llm

SYSTEM = (
    "You are a cloud platform engineer briefing a colleague on one proposed change to an AWS "
    "sensor telemetry platform. Write at most 3 short sentences: why the change, what it costs, "
    "what could go wrong. Use only the figures given, copied exactly. No new numbers."
)
PLAN_SYSTEM = (
    "You are a cloud platform engineer explaining to a developer why a release plan was held back. "
    "Write 2 short plain sentences from the facts given: what the policy found and why it matters. "
    "Use only figures that appear in the facts. No new numbers."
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


def _ask(system: str, text: str, visitor: str, fallback: str, allowed: set[str], need: bool,
         use_llm: bool) -> dict[str, str]:
    if not use_llm or not llm.enabled():
        return {"text": fallback, "source": llm.source_label(None)}
    try:
        reply = llm.chat(system, text, visitor, 110)
    except llm.LimitReached:
        return {"text": fallback, "source": "offline rules (free model limit reached)"}
    if reply and valid(reply.text, allowed, need):
        return {"text": reply.text, "source": llm.source_label(reply)}
    return {"text": fallback, "source": llm.source_label(reply, used_fallback=reply is not None)}


def explain(rec: dict[str, Any], use_llm: bool, visitor: str = "") -> dict[str, str]:
    return _ask(SYSTEM, prompt(rec), visitor, rec["rationale"], allowed_numbers(rec), True, use_llm)


def review_text(r: dict[str, Any]) -> str:
    if not r["findings"]:
        return "No policy rule matched this plan."
    ev = "; ".join(f"{f['rule'].replace('_', ' ')} at line {f['line']}" for f in r["findings"])
    fix = " ".join(dict.fromkeys(f["fix"] for f in r["findings"]))
    if r["verdict"] == "block":
        return f"Held by policy: {ev}. {fix}"
    if r["verdict"] == "needs_approval":
        return f"Needs a recorded approval: {ev}. {fix}"
    return f"Passes policy: {ev}."


def explain_review(r: dict[str, Any], use_llm: bool, visitor: str = "") -> dict[str, str]:
    fallback = review_text(r)
    if not r["findings"]:
        return {"text": fallback, "source": llm.source_label(None)}
    p = r["plan"]
    text = (f"Plan: {p['add']} to add, {p['change']} to change, {p['destroy']} to destroy. "
            f"Verdict: {r['verdict']}.\n" + "\n".join(f"line {f['line']}: {f['rule']}" for f in r["findings"]))
    return _ask(PLAN_SYSTEM, text, visitor, fallback, numbers(text) | numbers(fallback), False, use_llm)
