"""Plain-language notes through the shared LLM gateway, with a deterministic template.

The model phrases facts that code already computed. Its reply is accepted only if every
number it states appears in those facts; otherwise the template is shown and the label says so.
"""

from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass

SYSTEM = ("You are a platform engineer reviewing a service request for a company whose product handles sensitive support-line conversations. In at most two "
          "short sentences explain the finding to the product engineer who asked. Use only the facts given. "
          "Do not add numbers that are not in the facts.")
MAX_TOKENS = 60
TIMEOUT = 40


@dataclass
class Note:
    text: str
    tier: str
    label: str
    grounded: bool


def template(title: str, service: str, facts: dict, fix_text: str) -> str:
    detail = ", ".join(f"{k}={json.dumps(v)}" for k, v in sorted(facts.items()))
    return f"{title} on {service} ({detail}). Platform default: {fix_text}."


def _numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+", text))


def grounded(reply: str, facts_text: str) -> bool:
    return bool(reply.strip()) and len(reply) <= 600 and _numbers(reply) <= _numbers(facts_text)


def _gateway(prompt: str, visitor: str) -> tuple[str, str, str]:
    url = os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions"
    req = urllib.request.Request(
        url, data=json.dumps({"messages": [{"role": "system", "content": SYSTEM},
                                           {"role": "user", "content": prompt}],
                              "max_tokens": MAX_TOKENS}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor})
    for attempt in (0, 1):
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 - operator-set URL
                body = json.loads(resp.read())
            break
        except urllib.error.HTTPError as exc:
            if exc.code != 429 or attempt:
                raise
            time.sleep(min(float(exc.headers.get("Retry-After") or 10), 15))
    return (body["choices"][0]["message"]["content"].strip(),
            str(body.get("x_tier", "")), str(body.get("x_label", "")))


def explain(title: str, service: str, facts: dict, fix_text: str, meaning: str, visitor: str = "") -> Note:
    fallback = template(title, service, facts, fix_text)
    if not os.environ.get("LLM_GATEWAY_URL"):
        return Note(fallback, "offline", "deterministic template (no gateway configured)", True)
    facts_text = f"{title}; why it matters: {meaning}; service {service}; {json.dumps(facts, sort_keys=True)}; platform default: {fix_text}"
    try:
        text, tier, label = _gateway(f"Finding: {facts_text}", visitor)
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, OSError):
        return Note(fallback, "offline", "gateway unreachable: deterministic template", True)
    if tier == "offline" or not text:
        return Note(fallback, "offline", label or "gateway offline tier: deterministic template", True)
    if not grounded(text, facts_text):
        return Note(fallback, tier, f"{label}: reply rejected (stated a number not in the facts), template shown", False)
    return Note(text, tier, label, True)
