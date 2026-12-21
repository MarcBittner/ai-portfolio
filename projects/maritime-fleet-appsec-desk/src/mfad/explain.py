"""Model-written reviewer notes, grounded in computed facts. A reply is kept only when every figure of two or
more digits in it appears in the computed facts."""

from __future__ import annotations

import re
from typing import Any

from . import llm

_NUM = re.compile(r"\d[\d,]*\.?\d*")

DESIGN_SYSTEM = (
    "You are an application security engineer writing a short design-review note for a service team. "
    "Write at most 3 short sentences: the verdict, the top blockers and the first question. "
    "Use only the facts and figures given, copied exactly. No new numbers."
)
REGISTER_SYSTEM = (
    "You are an application security engineer summarising a threat-model register for a service owner. "
    "Write at most 3 short sentences: the open gaps, what to close first and why it matters. "
    "Use only the facts and figures given, copied exactly. No new numbers."
)
TRIAGE_SYSTEM = (
    "You are an application security lead writing a two-sentence remediation summary for engineering leadership. "
    "Use only the figures given, copied exactly. No new numbers."
)


def numbers(text: str) -> set[str]:
    return {m.rstrip(".,").replace(",", "") for m in _NUM.findall(text)}


def allowed_from(*texts: str) -> set[str]:
    out: set[str] = set()
    for t in texts:
        out |= numbers(t)
    return out


def valid(text: str, allowed: set[str], need_number: bool = True) -> bool:
    nums = {n for n in numbers(text) if len(n.replace(".", "")) >= 2}
    return bool(text.strip()) and nums <= allowed and (bool(nums) or not need_number)


def _ask(system: str, prompt: str, fallback: str, allowed: set[str], need: bool, use_llm: bool,
         visitor: str = "") -> dict[str, str]:
    if not use_llm or not llm.enabled():
        return {"text": fallback, "source": "rules-written note (no model configured)"}
    try:
        reply = llm.chat(system, prompt, visitor, 150)
    except llm.LimitReached:
        return {"text": fallback, "source": "rules-written note (free model limit reached)"}
    if reply and valid(reply.text, allowed, need):
        return {"text": reply.text, "source": llm.label(reply)}
    if reply is not None:
        return {"text": fallback, "source": "rules-written note (model output rejected by the number check)"}
    return {"text": fallback, "source": "rules-written note (no model answered)"}


def design_fallback(review: dict[str, Any]) -> str:
    if not review["findings"]:
        return f"Verdict: ship. No open findings from {review['checks_run']} checks on this design."
    top = review["findings"][:3]
    blockers = "; ".join(f"{f['title'].lower()} ({f['severity']})" for f in top)
    return f"Verdict: {review['verdict'].lower()}. Blockers: {blockers}. First question: {top[0]['question']}"


def design_note(label: str, review: dict[str, Any], use_llm: bool = True, visitor: str = "") -> dict[str, str]:
    lines = [f"Design: {label}", f"Verdict: {review['verdict']} (score {review['score']})"]
    for f in review["findings"][:5]:
        lines.append(f"- {f['severity']}: {f['title']} ({f['read']})")
    if review["findings"]:
        lines.append(f"Question: {review['findings'][0]['question']}")
    else:
        lines.append("No open findings.")
    fallback = design_fallback(review)
    text = "\n".join(lines)
    return _ask(DESIGN_SYSTEM, text, fallback, allowed_from(text, fallback), False, use_llm, visitor)


def register_fallback(app: dict[str, Any], rows: list[dict[str, Any]], summary: dict[str, Any]) -> str:
    gaps = [r for r in rows if not r["covered"]]
    if not gaps:
        return f"{app['name']}: every one of the {summary['triggered']} triggered threats has its control in place."
    top = gaps[:3]
    closing = "; ".join(f"{r['title'].lower()} ({r['rating']})" for r in top)
    return (f"{app['name']} has {summary['open']} open of {summary['triggered']} threats, exposure {summary['exposure']}. "
            f"Close first: {closing}.")


def register_note(app: dict[str, Any], rows: list[dict[str, Any]], summary: dict[str, Any],
                  use_llm: bool = True, visitor: str = "") -> dict[str, str]:
    gaps = [r for r in rows if not r["covered"]]
    lines = [f"Service: {app['name']}", f"Data class: {app['data']}",
             f"Open gaps: {summary['open']} of {summary['triggered']} threats; exposure {summary['exposure']}"]
    for r in gaps[:4]:
        lines.append(f"- {r['rating']}: {r['title']} -> {r['control']} (owner {r['owner']}, due in {r['due_days']} days)")
    fallback = register_fallback(app, rows, summary)
    text = "\n".join(lines)
    return _ask(REGISTER_SYSTEM, text, fallback, allowed_from(text, fallback), True, use_llm, visitor)


def triage_fallback(summary: dict[str, Any], top: list[dict[str, Any]]) -> str:
    if not top:
        return "No open findings in the register."
    first = top[0]
    return (f"{summary['total']} findings: {summary['open']} open, {summary['mitigating']} mitigating, "
            f"{summary['accepted']} accepted, {summary['closed']} closed; remaining exposure {summary['exposure_remaining']}. "
            f"First: {first['title']} ({first['severity']}, priority {first['priority']}, due in {first['due_days']} days).")


def triage_note(summary: dict[str, Any], top: list[dict[str, Any]], use_llm: bool = True,
                visitor: str = "") -> dict[str, str]:
    lines = [f"Findings: {summary['total']}", f"Open: {summary['open']}, closed: {summary['closed']}, "
             f"accepted: {summary['accepted']}, mitigating: {summary['mitigating']}",
             f"Remaining exposure: {summary['exposure_remaining']} of {summary['exposure_total']}"]
    for f in top[:4]:
        lines.append(f"- {f['severity']}: {f['title']} on {f['service']} (priority {f['priority']}, "
                     f"due in {f['due_days']} days, sources {', '.join(f['sources'])})")
    fallback = triage_fallback(summary, top)
    text = "\n".join(lines)
    return _ask(TRIAGE_SYSTEM, text, fallback, allowed_from(text, fallback), True, use_llm, visitor)
