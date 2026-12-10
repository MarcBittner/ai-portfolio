"""The model words the family summary; code checks every claim before a clinician can send it."""
from __future__ import annotations

import re

from . import llm, rules

SYSTEM = (
    "You write a short after-visit summary for a parent in plain English, at most 90 words. "
    "The visit has not happened yet, so say what will happen. Mention only the vaccines and checks in the facts, "
    "naming each vaccine exactly as written. Do not number the doses. Never give a medicine dose or a diagnosis."
)
SCREEN_WORDS = {"developmental screening": "developmental", "autism screening": "autism",
                "lead test": "lead", "vision check": "vision"}


def _names(facts: dict) -> list[str]:
    return [v["vaccine"] for v in facts["vaccines"] if v["status"] != "wait"]


def template(name: str, facts: dict) -> str:
    parts = [f"Here is the plan for {name}'s visit."]
    shots = _names(facts)
    parts.append(f"Vaccines today: {', '.join(shots)}." if shots else "No vaccines are needed today.")
    if facts["screenings"]:
        parts.append(f"We will also do: {', '.join(facts['screenings'])}.")
    if facts["growth"]:
        parts.append("We want to look more closely at weight gain and see you again soon.")
    parts.append(f"You told us: \"{facts['concerns']}\" We will talk about it together.")
    return " ".join(parts)


def check(text: str, facts: dict) -> list[str]:
    problems = []
    allowed = set(_names(facts))
    for vaccine, _, _ in rules.SCHEDULE:
        said = re.search(rf"\b{vaccine}\b", text, re.I)
        if said and vaccine not in allowed:
            problems.append(f"mentions {vaccine}, which is not due today")
        if vaccine in allowed and not said:
            problems.append(f"leaves out {vaccine}")
    for screen, word in SCREEN_WORDS.items():
        said = re.search(rf"\b{word}\b", text, re.I)
        if said and screen not in facts["screenings"] and word not in facts["concerns"].lower():
            problems.append(f"mentions a {screen} that is not due")
    if re.search(r"\b\d+(\.\d+)?\s?(mg|ml|milligrams?|millilit(er|re)s?|teaspoons?)\b", text, re.I):
        problems.append("gives a medicine dose")
    if re.search(r"\b(first|second|third|fourth|fifth|1st|2nd|3rd|4th|5th)\s+(\w+\s+)?(dose|shot|vaccine)", text, re.I):
        problems.append("numbers a dose")
    if re.search(r"\b(got|received|was given|we (checked|gave|did|completed|measured))\b", text, re.I):
        problems.append("says something already happened before the visit")
    if re.search(r"\b(diagnos\w+|your child has)\b", text, re.I):
        problems.append("states a diagnosis")
    return problems


def draft(name: str, facts: dict, use_model: bool, visitor: str = "") -> dict:
    fallback = template(name, facts)
    if not use_model:
        return {"text": fallback, "source": "built-in template", "rejected": None}
    prompt = (
        f"Child: {name}. Vaccines today: {', '.join(_names(facts)) or 'none'}. "
        f"Checks today: {', '.join(facts['screenings']) or 'none'}. "
        f"Weight needs follow-up: {'yes' if facts['growth'] else 'no'}. Parent concern: {facts['concerns']}"
    )
    reply = llm.chat(SYSTEM, prompt, visitor, max_tokens=160)
    if reply is None:
        return {"text": fallback, "source": llm.source_label(None), "rejected": None}
    problems = check(reply.text, facts)
    if problems:
        return {"text": fallback, "source": llm.source_label(reply, used_fallback=True),
                "rejected": {"text": reply.text, "problems": problems, "model": llm.source_label(reply)}}
    return {"text": reply.text, "source": llm.source_label(reply), "rejected": None}
