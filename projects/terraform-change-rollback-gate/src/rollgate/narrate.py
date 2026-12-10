"""The model writes the note for the change reviewer; the code rejects it if it contradicts the review."""

from __future__ import annotations

import re

from . import llm
from .rules import STRATEGIES, Review

SYSTEM = "You write change-control notes. Reply with two short plain sentences: the main risk, then how to roll back. Use only the facts given. Do not say whether it is approved."


def template(r: Review) -> str:
    if not r.findings:
        return "This plan changes nothing."
    top = r.findings[0]
    return f"Main risk: {top.address}. {top.reason} Rollback: {STRATEGIES[r.strategy][1]}"


def whole_sentences(text: str) -> str:
    text = text.strip()
    cut = max(text.rfind(". "), len(text) - 1 if text.endswith(".") else -1)
    return text[: cut + 1] if cut > 0 else text


def problem_with(text: str, r: Review) -> str:
    known = {f.address for f in r.findings}
    for ref in re.findall(r"\b(?:aws|datadog)_[a-z0-9_]+\.[a-z0-9_]+", text):
        if ref not in known:
            return f"it named {ref}, which is not in the plan"
    if r.verdict == "block" and re.search(r"\b(safe to (apply|merge|deploy)|approved|low[- ]risk)\b", text, re.I):
        return "it called a blocked change safe"
    if r.strategy == "none" and re.search(r"\b(can|simply|just) (be )?(roll(ed)? back|revert)", text, re.I):
        return "it claimed a rollback that does not exist"
    return ""


def note(r: Review, visitor: str = "") -> dict:
    facts = "\n".join(f"- {f.address} ({f.action}): {f.reason}" for f in r.findings[:3])
    facts += f"\nRollback plan: {STRATEGIES[r.strategy][1]}"
    try:
        a = llm.chat(SYSTEM, facts, visitor=visitor, max_tokens=60, timeout=110)
    except llm.LLMUnavailable as exc:
        return {"text": template(r), "source": f"written by code (model unavailable: {exc})"}
    text = whole_sentences(a.text)
    problem = problem_with(text, r)
    if problem:
        return {"text": template(r), "source": f"written by code (model note rejected: {problem})", "rejected": text}
    return {"text": text, "source": f"written by {a.label} ({a.tier} tier), checked against the plan"}
