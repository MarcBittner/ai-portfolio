"""A note to the business partner: a model drafts it, code checks every figure, a template covers failure."""

from __future__ import annotations

import re

from . import llm

SYSTEM = ("You write a short, plain note from a reporting analyst to a finance and sales partner. "
          "Use only the figures given, written exactly as given. No other numbers. At most 90 words. No greeting.")


def money(cents: int) -> str:
    sign = "-" if cents < 0 else ""
    return f"{sign}${abs(cents) / 100:,.0f}"


def facts(t: dict) -> list[str]:
    lines = [f"Power BI bookings: {money(t['report_cents'])}", f"NetSuite orders: {money(t['netsuite_cents'])}",
             f"Difference: {money(t['gap_cents'])}"]
    lines += [f"{g['label']}: {money(g['effect_cents'])}" for g in t["groups"]]
    return lines


def template(t: dict) -> str:
    return "November bookings check. " + ". ".join(facts(t)) + "."


def check(text: str, t: dict) -> list[str]:
    allowed = set(re.findall(r"\$[\d,]+", " ".join(facts(t))))
    problems = [f"{x.rstrip(',')} is not a figure on this tie-out" for x in re.findall(r"\$[\d,]+", text)
                if x.rstrip(",") not in allowed]
    if money(abs(t["gap_cents"])) not in text:
        problems.append("the difference is missing")
    return problems


def draft(t: dict, visitor: str = "") -> dict:
    try:
        reply = llm.chat(SYSTEM, "\n".join(facts(t)), visitor=visitor, max_tokens=220, timeout=30.0)
    except llm.GatewayUnavailable:
        return {"text": template(t), "source": "template", "reason": "no language model is reachable"}
    text = reply["text"].strip()
    problems = check(text, t)
    if problems:
        return {"text": template(t), "source": "template", "reason": "draft rejected: " + "; ".join(problems)}
    return {"text": text, "source": "model", "reason": "every figure matched the tie-out"}
