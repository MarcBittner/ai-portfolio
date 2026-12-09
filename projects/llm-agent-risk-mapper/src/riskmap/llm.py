"""Executive summary through the shared LLM gateway, with a deterministic template.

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

SYSTEM = ("You are an AI security engineer writing two short sentences for a CISO about an AI agent review. Say what the main risk is and what must "
          "happen before launch. Use only the facts given. Do not add numbers that are not in the facts.")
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
    d = rev["by_decision"]
    block = d.get("fix before launch", 0)
    top = next((f for f in sorted(rev["findings"], key=lambda f: (["critical", "high", "medium", "low"].index(f["severity"]), -len(f["tools"])))), None)
    lead = f"The most serious finding is: {top['title'].lower()} ({top['severity']})." if top else "No finding was raised."
    facts = (f"Agent {rev['agent']} has {len(rev['tools'])} tools. {len(rev['findings'])} findings: {block} must be fixed before launch, {d.get('monitor with a named control', 0)} "
             f"need a monitored control, {d.get('accept with sign-off', 0)} can be accepted with sign-off. {lead} "
             f"Risk score {rev['score']}, {rev['score_after']} after the proposed fixes. Mapped to {len(rev['owasp'])} OWASP LLM items and {len(rev['atlas'])} ATLAS techniques.")
    if not rev["findings"]:
        return facts, f"No finding was raised for {rev['agent']}: permissions are scoped, writes need approval and calls are logged."
    return facts, (f"{rev['agent']} has {len(rev['findings'])} findings; {block} must be fixed before launch. {lead} "
                   f"The proposed fixes bring the risk score from {rev['score']} to {rev['score_after']}.")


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
