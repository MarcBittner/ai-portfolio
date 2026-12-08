"""Risk explanations through the shared LLM gateway, with a deterministic template.

The model phrases facts that code already computed. Its reply is accepted only if every
number it states appears in those facts; otherwise the template is shown and the label says so.
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass

SYSTEM = ("You are a network infrastructure reviewer for a Kubernetes node. In at most two short sentences "
          "explain the risk of the finding and what the proposed change does. Use only the facts given. "
          "Do not add numbers that are not in the facts.")
MAX_TOKENS = 60
TIMEOUT = 40


@dataclass
class Explanation:
    text: str
    tier: str
    label: str
    grounded: bool


def facts_text(title: str, meaning: str, subject: str, facts: dict, flows: int, commands: int, revert: int) -> str:
    return (f"{title}; {meaning}; subject {subject}; facts {json.dumps(facts, sort_keys=True)}; "
            f"{flows} flow check(s) affected; change is {commands} command(s) with automatic revert after {revert} seconds")


def template(title: str, subject: str, facts: dict, flows: int, commands: int, revert: int) -> str:
    detail = ", ".join(f"{k}={json.dumps(v)}" for k, v in sorted(facts.items()))
    return (f"{title} ({subject}; {detail}). {flows} flow check(s) are affected. The proposed change is "
            f"{commands} command(s) and reverts itself after {revert} seconds unless the probes pass.")


def _numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+", text))


def grounded(reply: str, facts: str) -> bool:
    return bool(reply.strip()) and len(reply) <= 600 and _numbers(reply) <= _numbers(facts)


def _gateway(prompt: str, visitor: str) -> tuple[str, str, str]:
    url = os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions"
    req = urllib.request.Request(
        url, data=json.dumps({"messages": [{"role": "system", "content": SYSTEM},
                                           {"role": "user", "content": prompt}],
                              "max_tokens": MAX_TOKENS}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 - operator-set URL
        body = json.loads(resp.read())
    return (body["choices"][0]["message"]["content"].strip(),
            str(body.get("x_tier", "")), str(body.get("x_label", "")))


def explain(title: str, meaning: str, subject: str, facts: dict, flows: int, commands: int, revert: int,
            visitor: str = "") -> Explanation:
    fallback = template(title, subject, facts, flows, commands, revert)
    if not os.environ.get("LLM_GATEWAY_URL"):
        return Explanation(fallback, "offline", "deterministic template (no gateway configured)", True)
    ft = facts_text(title, meaning, subject, facts, flows, commands, revert)
    try:
        text, tier, label = _gateway(f"Finding: {ft}", visitor)
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, OSError):
        return Explanation(fallback, "offline", "gateway unreachable: deterministic template", True)
    if tier == "offline" or not text:
        return Explanation(fallback, "offline", label or "gateway offline tier: deterministic template", True)
    if not grounded(text, ft):
        return Explanation(fallback, tier, f"{label}: reply rejected (stated a number not in the facts), template shown", False)
    return Explanation(text, tier, label, True)
