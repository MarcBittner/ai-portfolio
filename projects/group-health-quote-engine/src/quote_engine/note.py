"""Code writes the figures. The model writes only the opening that answers the broker, and may not state a figure:
a correct amount with the wrong label would pass any check that only matches numbers."""
from __future__ import annotations

import re

from . import llm, rules

SYSTEM = ("You write the opening of a reply from a health plan to an insurance broker. Write two warm, plain sentences that respond to what the broker said. "
          "No numbers, prices or percentages. Make no promises about price or coverage. No greeting, no sign-off. The figures are added below your text.")

CHECKS = [
    (re.compile(r"\d|\$|%|\b(?:dollars?|percent|hundred|thousand|half)\b", re.I), "states a figure ('{}'); only code writes figures"),
    (re.compile(r"\b(?:guarantee\w*|final|bound|locked[ -]in|approved|cheapest|lowest|free|(?:is|are|will be|fully) covered)\b", re.I),
     "promises something a proposal cannot ('{}')"),
    (re.compile(r"https?://|www\.|\S+@\S+\.\w+", re.I), "adds a link or address ('{}')"),
]
MAX_WORDS = 90


def chosen(q: dict) -> dict:
    return next(p for p in q["plans"] if p["key"] == q["selected"])


def check(opening: str, q: dict) -> list[str]:
    problems = [message.format(found.group()) for pattern, message in CHECKS if (found := pattern.search(opening))]
    for key, plan in rules.PLANS.items():
        if key != q["selected"] and plan["name"].lower() in opening.lower():
            problems.append(f"brings in a different plan ({plan['name']})")
    if len(opening.split()) > MAX_WORDS:
        problems.append(f"runs past {MAX_WORDS} words")
    if not opening.strip():
        problems.append("is empty")
    return problems


def figures(q: dict) -> str:
    p = chosen(q)
    return (f"{p['name']}, quote {q['quote_id']}\n"
            f"Total monthly premium: {p['monthly']} for {q['enrolled']} enrolled employees\n"
            f"Employer pays: {p['employer']} a month ({q['contribution']}% of each employee's own premium)\n"
            f"Employees pay: {p['employees']} a month together, {p['avg_employee']} on average, including dependents\n"
            f"Deductible: {p['deductible']}\n"
            "A proposal, subject to review.")


def template(q: dict) -> str:
    return f"Thanks for sending the census. Here is our {chosen(q)['name']} proposal for your client, with the full breakdown below."


def draft(q: dict, broker_message: str = "", visitor: str = "") -> dict:
    if q["status"] != "ready":
        return {"blocked": True, "reason": "The quote is on hold. No note is written until the census problems are fixed."}

    def result(opening: str, source: str, rejected: dict | None = None) -> dict:
        return {"blocked": False, "opening": opening, "figures": figures(q), "source": source, "rejected": rejected}

    prompt = f"Plan being proposed: {chosen(q)['name']}.\nThe broker said: {broker_message.strip() or 'Please send a proposal.'}"
    try:
        reply = llm.chat(SYSTEM, prompt, visitor, max_tokens=120)
    except llm.LimitReached:
        return result(template(q), "offline template (this visitor's free model allowance is used up)")
    if reply is None:
        return result(template(q), "offline template (no model answered)")
    problems = check(reply.text, q)
    if problems:
        return result(template(q), "offline template (model draft rejected by the checks)", {"draft": reply.text, "problems": problems})
    return result(reply.text, llm.source_label(reply))
