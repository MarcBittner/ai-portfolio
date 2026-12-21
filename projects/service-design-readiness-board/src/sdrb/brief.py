"""Grounded reviewer notes. Code owns the facts; a model reply is kept only if every figure of two or more
digits in it appears in the computed facts. Otherwise a rules-written note is returned and labelled as such."""

from __future__ import annotations

import re

from sdrb import llm

DESIGN_SYSTEM = (
    "You are a staff engineer writing a short note to the team that submitted a service design. "
    "In at most 3 plain sentences, state the verdict, the main blockers, and the one question that matters most. "
    "Use only the facts given. Do not add numbers that are not in the facts."
)
_NUM = re.compile(r"\d[\d,]*\.?\d*")


def numbers(text: str) -> set[str]:
    return {m.rstrip(".,").replace(",", "") for m in _NUM.findall(text)}


def valid(text: str, allowed: set[str]) -> bool:
    nums = {n for n in numbers(text) if len(n.replace(".", "")) >= 2}
    return bool(text.strip()) and nums <= allowed


def _ask(system: str, prompt: str, fallback: str, visitor: str, use_model: bool) -> dict[str, str]:
    if not use_model or not llm.enabled():
        return {"text": fallback, "source": "rules-written note (no model configured)"}
    try:
        reply = llm.chat(system, prompt, visitor, 160)
    except llm.LimitReached:
        return {"text": fallback, "source": "rules-written note (model limit reached)"}
    if reply and valid(reply.text, numbers(prompt) | numbers(fallback)):
        return {"text": reply.text, "source": llm.label(reply)}
    source = "rules-written note (model reply rejected)" if reply else "rules-written note (no model answered)"
    return {"text": fallback, "source": source}


def design_fallback(review: dict) -> str:
    if not review["findings"]:
        return f"Verdict: ship. No open findings from {review['checks_run']} checks on this design."
    top = sorted(review["findings"], key=lambda f: -{"critical": 3, "high": 2, "medium": 1}[f["severity"]])[:3]
    blockers = "; ".join(f"{f['title'].lower()} ({f['severity']})" for f in top)
    return f"Verdict: {review['verdict'].lower()}. Blockers: {blockers}. First question: {top[0]['question']}"


def design_note(label: str, review: dict, use_model: bool = True, visitor: str = "") -> dict[str, str]:
    lines = [f"Design: {label}", f"Verdict: {review['verdict']} (score {review['score']})"]
    for f in review["findings"][:5]:
        lines.append(f"- {f['severity']}: {f['title']} ({f['read']})")
    if review["findings"]:
        lines.append(f"Question: {review['findings'][0]['question']}")
    else:
        lines.append("No open findings.")
    return _ask(DESIGN_SYSTEM, "\n".join(lines), design_fallback(review), visitor, use_model)
