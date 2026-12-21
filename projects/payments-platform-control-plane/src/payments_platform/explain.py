"""LLM explanation of a recommendation or a diagnosis. Code owns the facts: a reply is kept only
if every figure in it appears in the computed facts."""

from __future__ import annotations

import re
from typing import Any

from . import llm

SYSTEM = (
    "You are a platform engineer briefing a colleague on one proposed change to a card-processing "
    "platform (EKS, CockroachDB, Kafka, Temporal, Redis, Terraform/Pulumi and CI/CD). Write at most 3 "
    "short sentences: why the change, what it costs, what could go wrong. Use only the figures given, "
    "copied exactly. No new numbers."
)
DIAG_SYSTEM = (
    "You are a platform engineer explaining to an on-call engineer why a service is failing. Write at most "
    "2 or 3 plain sentences from the facts given: the cause, the fix, and the plan risk if there is one. "
    "Do not repeat the labels. Use only figures that appear in the facts. No new numbers."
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
        reply = llm.chat(system, text, visitor, 160)
    except llm.LimitReached:
        return {"text": fallback, "source": "offline rules (free model limit reached)"}
    if reply and valid(reply.text, allowed, need):
        return {"text": reply.text, "source": llm.source_label(reply)}
    return {"text": fallback, "source": llm.source_label(reply, used_fallback=reply is not None)}


def explain(rec: dict[str, Any], use_llm: bool, visitor: str = "") -> dict[str, str]:
    return _ask(SYSTEM, prompt(rec), visitor, rec["rationale"], allowed_numbers(rec), True, use_llm)


def diagnosis_text(d: dict[str, Any]) -> str:
    if not d["cause"]:
        return "No known failure signature in these logs."
    ev = "; ".join(f"line {e['line']}" for e in d["evidence"])
    out = f"Cause: {d['cause'].replace('_', ' ')} (evidence: {ev or 'terraform plan'}). {d['fix']}"
    if d["plan_risk"] != "none":
        out += f" Plan risk: {d['plan_risk']}."
    return out


def explain_diagnosis(d: dict[str, Any], use_llm: bool, visitor: str = "") -> dict[str, str]:
    if not d["cause"]:
        return {"text": diagnosis_text(d), "source": llm.source_label(None)}
    ev = "\n".join(f"line {e['line']}: {e['text']}" for e in d["evidence"])
    p = d["plan"]
    plan = (f"\nPlan: {p['add']} to add, {p['change']} to change, {p['destroy']} to destroy; "
            f"risk {d['plan_risk']}") if p else ""
    text = (f"Problem found by the log rules: {d['cause'].replace('_', ' ')}.\nLog lines:\n{ev}\n"
            f"Suggested fix: {d['fix']}{plan}")
    allowed = numbers(text) | numbers(diagnosis_text(d))
    return _ask(DIAG_SYSTEM, text, visitor, diagnosis_text(d), allowed, False, use_llm)
