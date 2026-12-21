"""Grounded reviewer notes. Code owns the facts; a model reply is kept only if every figure of two or more
digits in it appears in the computed facts. Otherwise a rules-written note is returned and labelled as such."""

from __future__ import annotations

import re

from bsad import llm

DESIGN_SYSTEM = (
    "You are a security architect writing a short note to the engineering team that submitted a backend design. "
    "In at most 3 plain sentences, state the verdict, the main blockers, and the one question that matters most. "
    "Use only the facts given. Do not add numbers that are not in the facts."
)
RISK_SYSTEM = (
    "You are a security architect writing a short note for engineering leadership about one service's open risks. "
    "In at most 3 plain sentences, name the biggest gaps and what closes them first. "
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


def risk_fallback(app: dict, rows: list[dict]) -> str:
    gaps = [r for r in rows if not r["covered"]]
    if not gaps:
        return f"{app['name']}: every triggered threat has its control in place."
    top = gaps[:3]
    closing = "; ".join(f"{r['control'].lower()} for {r['title'].lower()}" for r in top)
    return f"{app['name']} has {len(gaps)} open of {len(rows)} threats. Close first: {closing}."


def register_note(app: dict, rows: list[dict], use_model: bool = True, visitor: str = "") -> dict[str, str]:
    gaps = [r for r in rows if not r["covered"]]
    lines = [f"Service: {app['name']}", f"Data class: {app['data']}", f"Open gaps: {len(gaps)} of {len(rows)} threats"]
    for r in gaps[:4]:
        lines.append(f"- {r['inherent_rating']}: {r['title']} -> {r['control']} (owner {r['owner']}, "
                     f"due in {r['due_days']} days)")
    return _ask(RISK_SYSTEM, "\n".join(lines), risk_fallback(app, rows), visitor, use_model)
