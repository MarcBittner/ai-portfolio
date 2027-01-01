"""One short release note. A model may word it; code checks it against the facts, else the rule text is used."""

import json
import os
import re

import httpx

SYSTEM = ("Write a release note of at most two sentences for an engineer. Start with the decision, exactly "
          "'Release' or 'Do not release'. Use no number that is not in the facts. Plain words.")


def gateway(system: str, prompt: str) -> str:
    reply = httpx.post(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        json={"model": os.environ.get("LLM_MODEL", "default"), "max_tokens": 150,
              "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}]},
        timeout=6,
    )
    reply.raise_for_status()
    body = reply.json()
    if body.get("x_tier") == "offline":
        raise ValueError("no model available")
    return body["choices"][0]["message"]["content"].strip()


def rule_text(facts: dict) -> str:
    decision = "Release" if facts["release"] else "Do not release"
    return (f"{decision}: {facts['reason']}. Right answers went from {facts['right_before']} to "
            f"{facts['right_after']} of 40.")


def holds(text: str, facts: dict) -> bool:
    decision = "Release" if facts["release"] else "Do not release"
    known = set(re.findall(r"\d+", rule_text(facts))) | set(facts["worse"])
    return len(text) <= 320 and text.startswith(decision) and set(re.findall(r"\d+", text)) <= known


def release_note(facts: dict, chat=gateway) -> dict:
    if chat is not gateway or os.environ.get("LLM_GATEWAY_URL"):
        try:
            text = chat(SYSTEM, json.dumps(facts))
            if holds(text, facts):
                return {"text": text, "by": "model"}
        except (httpx.HTTPError, OSError, ValueError, KeyError, IndexError, TypeError, AttributeError):
            pass
    return {"text": rule_text(facts), "by": "rule"}
