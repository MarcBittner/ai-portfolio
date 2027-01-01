"""One short release note, worded by a fixed rule. A wording passed in as `chat` is used only if it holds to the facts."""

import json
import re

import httpx

SYSTEM = ("Write a release note of at most two sentences for an engineer. Start with the decision, exactly "
          "'Release' or 'Do not release'. Use no number that is not in the facts. Plain words.")


def rule_text(facts: dict) -> str:
    decision = "Release" if facts["release"] else "Do not release"
    return (f"{decision}: {facts['reason']}. Right answers went from {facts['right_before']} to "
            f"{facts['right_after']} of 40.")


def holds(text: str, facts: dict) -> bool:
    decision = "Release" if facts["release"] else "Do not release"
    known = set(re.findall(r"\d+", rule_text(facts))) | set(facts["worse"])
    return len(text) <= 320 and text.startswith(decision) and set(re.findall(r"\d+", text)) <= known


def release_note(facts: dict, chat=None) -> dict:
    if chat:
        try:
            text = chat(SYSTEM, json.dumps(facts))
            if holds(text, facts):
                return {"text": text, "by": "model"}
        except (httpx.HTTPError, OSError, ValueError, KeyError, IndexError, TypeError, AttributeError):
            pass
    return {"text": rule_text(facts), "by": "rule"}
