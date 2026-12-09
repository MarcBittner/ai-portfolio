"""Plain-language summary through the shared LLM gateway, with a deterministic template.

The model phrases facts that code computed. Its reply is accepted only if every number it states appears in those facts.
"""

from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass

SYSTEM = ("You are a site reliability engineer writing a two sentence status note for the engineering lead of an AI backend. Say whether the reliability target is at risk and what to do first. "
          "Use only the facts given. Do not add numbers that are not in the facts.")
TIMEOUT = 40
BUSY_RETRIES = 2


@dataclass
class Explanation:
    text: str
    tier: str
    label: str
    grounded: bool


def _numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+", text))


def grounded(reply: str, facts: str) -> bool:
    return bool(reply.strip()) and len(reply) <= 600 and _numbers(reply) <= _numbers(facts)


def summary_facts(rev: dict) -> tuple[str, str]:
    b, c = rev["budget"], rev["chain"]
    n = len(rev["findings"])
    facts = (f"Service {rev['service']}, objective {rev['slo']['target']} percent over {rev['slo']['window_days']} days. Burn rate {b['burn_1h']} over 1 hour, {b['burn_6h']} over 6 hours. "
             f"Error budget used {b['used_pct']} percent, {b['days_left']} days left at the current rate. The model chain gives {c['effective_pct']} percent. {n} findings, {rev['actions']} need an operator action.")
    template = (f"Burn rate is {b['burn_1h']} over the last hour and {b['burn_6h']} over six hours; {b['used_pct']}% of the budget is used. "
                f"The model chain gives {c['effective_pct']}% against a {rev['slo']['target']}% target. {n} findings, {rev['actions']} need an operator action.")
    return facts, template


def _gateway(prompt: str, visitor: str, max_tokens: int) -> tuple[str, str, str]:
    url = os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions"
    req = urllib.request.Request(
        url, data=json.dumps({"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}], "max_tokens": max_tokens}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 - operator-set URL
        body = json.loads(resp.read())
    return body["choices"][0]["message"]["content"].strip(), str(body.get("x_tier", "")), str(body.get("x_label", ""))


def _retryable(exc: urllib.error.HTTPError) -> bool:
    try:
        return bool(json.loads(exc.read())["error"]["retryable"])
    except (ValueError, KeyError, TypeError):
        return False


def explain(facts: str, template: str, visitor: str = "", max_tokens: int = 90) -> Explanation:
    if not os.environ.get("LLM_GATEWAY_URL"):
        return Explanation(template, "offline", "deterministic template (no gateway configured)", True)
    try:
        for attempt in range(BUSY_RETRIES):
            try:
                text, tier, label = _gateway(facts, visitor, max_tokens)
                break
            except urllib.error.HTTPError as exc:
                if exc.code == 429 and attempt < BUSY_RETRIES - 1 and _retryable(exc):
                    time.sleep(min(int(exc.headers.get("retry-after") or 10), 12))
                    continue
                raise
    except urllib.error.HTTPError as exc:
        return Explanation(template, "offline", f"gateway busy or limited (HTTP {exc.code}): deterministic template", True)
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, OSError):
        return Explanation(template, "offline", "gateway unreachable: deterministic template", True)
    if tier == "offline" or not text:
        return Explanation(template, "offline", label or "gateway offline tier: deterministic template", True)
    if not grounded(text, facts):
        return Explanation(template, tier, f"{label}: reply rejected (stated a number not in the facts), template shown", False)
    return Explanation(text, tier, label, True)
