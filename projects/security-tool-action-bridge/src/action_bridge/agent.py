"""Second try for the agent, through an OpenAI-compatible gateway if one is set.

It sees the candidates as numbered facts and must name the one that settles it."""

from __future__ import annotations

import http.client
import json
import os
import re
import urllib.request

TIMEOUT = 8
SYSTEM = (
    "You repair a security tool call whose target matched several devices. Pick the device the alert is about. "
    "Only an address lease that covers the alert time settles it. How recently a device was seen does not. "
    'Answer with JSON only: {"device": "<device id>", "fact": "<fact id>"}. '
    'If no fact settles it, answer {"device": "none", "fact": "none"}.'
)


def ask_model(prompt: str) -> object:
    url = os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions"
    payload = {
        "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}],
        "max_tokens": 200,
        "temperature": 0,
    }
    if os.environ.get("LLM_MODEL"):
        payload["model"] = os.environ["LLM_MODEL"]
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), headers={"content-type": "application/json"})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 - address set by the operator
        text = json.loads(resp.read())["choices"][0]["message"]["content"]
    found = re.search(r"\{.*\}", text, re.S)
    return json.loads(found.group()) if found else None


def rule_pick(facts: list[dict]) -> dict | None:
    """The one fact that settles the target, or None when no fact, or more than one device, qualifies."""
    settling = [f for f in facts if f["settles"]]
    return settling[0] if len({f["device"] for f in settling}) == 1 else None


def choose(prompt: str, facts: list[dict]) -> tuple[dict | None, str]:
    """Returns the settling fact and a line that says who picked it."""
    by_rule = rule_pick(facts)
    if not os.environ.get("LLM_GATEWAY_URL"):
        return by_rule, "Rule in code (no model is configured)"
    try:
        answer = ask_model(prompt)
    except (OSError, http.client.HTTPException, ValueError, KeyError, IndexError, TypeError):
        return by_rule, "Rule in code (the model gave no answer)"
    if isinstance(answer, dict):
        if by_rule and answer.get("device") == by_rule["device"] and answer.get("fact") == by_rule["id"]:
            return by_rule, "Model, and code confirmed the fact it named"
        if by_rule is None and answer.get("device") == "none":
            return None, "Model and code agree: nothing settles it"
    return by_rule, "Rule in code (the model's answer was rejected: its fact does not settle the target)"
