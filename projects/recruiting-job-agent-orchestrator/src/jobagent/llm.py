"""Explanations through the shared LLM gateway, with a deterministic template.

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

SYSTEM = (
    "You are a recruiting operations analyst. In at most two short sentences explain the situation of the "
    "finding for the recruiter. Use only the facts given. Do not add numbers that are not in the facts."
)
MAX_TOKENS = 60
TIMEOUT = 40


@dataclass
class Explanation:
    text: str
    tier: str
    label: str
    grounded: bool


def template(title: str, subject: str, facts: dict, fix: str) -> str:
    detail = ", ".join(f"{k}={json.dumps(v)}" for k, v in sorted(facts.items()))
    return f"{title} on {subject} ({detail}). Proposed fix: {fix}."


def _numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+", text))


def grounded(reply: str, facts_text: str) -> bool:
    return bool(reply.strip()) and len(reply) <= 600 and _numbers(reply) <= _numbers(facts_text)


def _gateway(prompt: str, visitor: str) -> tuple[str, str, str]:
    url = os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions"
    req = urllib.request.Request(
        url,
        data=json.dumps(
            {"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}], "max_tokens": MAX_TOKENS}
        ).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
    )
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 - operator-set URL
        body = json.loads(resp.read())
    return (body["choices"][0]["message"]["content"].strip(), str(body.get("x_tier", "")), str(body.get("x_label", "")))


def explain(title: str, subject: str, facts: dict, fix: str, meaning: str, visitor: str = "") -> Explanation:
    fallback = template(title, subject, facts, fix)
    if not os.environ.get("LLM_GATEWAY_URL"):
        return Explanation(fallback, "offline", "deterministic template (no gateway configured)", True)
    facts_text = f"{title}; meaning: {meaning}; {subject}; {json.dumps(facts, sort_keys=True)}; fix: {fix}"
    try:
        text, tier, label = _gateway(f"Finding: {facts_text}", visitor)
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, OSError):
        return Explanation(fallback, "offline", "gateway unreachable: deterministic template", True)
    if tier == "offline" or not text:
        return Explanation(fallback, "offline", label or "gateway offline tier: deterministic template", True)
    if not grounded(text, facts_text):
        return Explanation(fallback, tier, f"{label}: reply rejected (stated a number not in the facts), template shown", False)
    return Explanation(text, tier, label, True)
