"""Grounded notes. A model reply is kept only if every figure of two or more digits in it appears in the facts."""

from __future__ import annotations

import re

from scsd import llm

SYSTEM = (
    "You are a staff engineer writing a short note to product and partner engineering about one sync run of a SaaS connector. "
    "In at most 3 plain sentences, say what happened, what the cause is, and the one fix that matters most. "
    "Use only the facts given. Do not add numbers that are not in the facts."
)
_NUM = re.compile(r"\d[\d,]*\.?\d*")


def numbers(text: str) -> set[str]:
    return {m.rstrip(".,").replace(",", "") for m in _NUM.findall(text)}


def valid(text: str, allowed: set[str]) -> bool:
    nums = {n for n in numbers(text) if len(n.replace(".", "")) >= 2}
    return bool(text.strip()) and nums <= allowed


def facts(res: dict, diag: list[dict]) -> str:
    rec = res["reconciliation"]
    lines = [f"Connector: {res['connector']}, scenario: {res['scenario']}, client: {res['policy']}",
             f"Result: {res['final']}; {rec['stored_distinct']} of {rec['source_objects']} objects stored ({rec['coverage_pct']}% coverage), "
             f"{rec['duplicate_rows']} duplicate rows",
             f"Calls: {res['calls']}, rejected by rate limit: {res['rejected_429']}"]
    for d in diag[:3]:
        lines.append(f"- {d['title']}: {d['cause']} Fix: {d['fix']} Owner: {d['owner']}")
    return "\n".join(lines)


def fallback(res: dict, diag: list[dict]) -> str:
    rec = res["reconciliation"]
    if not diag:
        return (f"The {res['policy']} client finished: {rec['stored_distinct']} of {rec['source_objects']} objects stored, "
                f"{res['calls']} calls, no duplicates. Nothing to fix.")
    d = diag[0]
    return (f"The {res['policy']} client ended {res['final']} with {rec['coverage_pct']}% coverage. Cause: {d['cause']} "
            f"Fix: {d['fix']} Owner: {d['owner']}.")


def note(res: dict, diag: list[dict], use_model: bool = True, visitor: str = "") -> dict[str, str]:
    fb, prompt = fallback(res, diag), facts(res, diag)
    if not use_model or not llm.enabled():
        return {"text": fb, "source": "rules-written note (no model configured)"}
    try:
        reply = llm.chat(SYSTEM, prompt, visitor, 160)
    except llm.LimitReached:
        return {"text": fb, "source": "rules-written note (model limit reached)"}
    if reply and valid(reply.text, numbers(prompt) | numbers(fb)):
        return {"text": reply.text, "source": llm.label(reply)}
    return {"text": fb, "source": "rules-written note (model reply rejected)" if reply else "rules-written note (no model answered)"}
