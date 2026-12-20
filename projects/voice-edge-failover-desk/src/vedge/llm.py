"""Short notes through the shared LLM gateway, with a deterministic template.

The model rewords facts that code already computed. A reply is accepted only if every number in it appears in the facts, it is short, and it does not claim a change was applied."""

from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass

SYSTEM = ("You are a site reliability engineer writing a short note for an on-call channel. In at most two short sentences, in plain words, say what is wrong and what the recommended change does. "
          "Use only the facts given. Do not add numbers that are not in the facts. Do not say a change has been applied.")
TIMEOUT = 60
BUSY_RETRIES = 2
CLAIMS = re.compile(r"\b(has been|have been|was|were)\b", re.I)


@dataclass
class Note:
    text: str
    tier: str
    label: str
    grounded: bool


def _numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+", text))


def grounded(reply: str, facts: str, strict_claims: bool = True) -> bool:
    return bool(reply.strip()) and len(reply) <= 600 and _numbers(reply) <= _numbers(facts) and not (strict_claims and CLAIMS.search(reply))


def _ev(e: dict) -> str:
    return "; ".join(f"{k.replace('_', ' ')} {', '.join(map(str, v)) if isinstance(v, list) else v}" for k, v in e.items())


def _gateway(prompt: str, visitor: str, max_tokens: int, system: str) -> tuple[str, str, str]:
    url = os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions"
    req = urllib.request.Request(
        url, data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}], "max_tokens": max_tokens}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 - operator-set URL
        body = json.loads(resp.read())
    return body["choices"][0]["message"]["content"].strip(), str(body.get("x_tier", "")), str(body.get("x_label", ""))


def _retryable(exc: urllib.error.HTTPError) -> bool:
    try:
        return bool(json.loads(exc.read())["error"]["retryable"])
    except (ValueError, KeyError, TypeError):
        return False


def narrate(facts: str, template: str, visitor: str = "", max_tokens: int = 60) -> Note:
    if not os.environ.get("LLM_GATEWAY_URL"):
        return Note(template, "offline", "deterministic template (no gateway configured)", True)
    try:
        for attempt in range(BUSY_RETRIES):
            try:
                text, tier, label = _gateway(facts, visitor, max_tokens, SYSTEM)
                break
            except urllib.error.HTTPError as exc:
                if exc.code == 429 and attempt < BUSY_RETRIES - 1 and _retryable(exc):
                    time.sleep(min(int(exc.headers.get("retry-after") or 10), 12))
                    continue
                raise
    except urllib.error.HTTPError as exc:
        return Note(template, "offline", f"gateway busy or limited (HTTP {exc.code}): deterministic template", True)
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, OSError):
        return Note(template, "offline", "gateway unreachable: deterministic template", True)
    if tier == "offline" or not text:
        return Note(template, "offline", label or "gateway offline tier: deterministic template", True)
    if not grounded(text, facts):
        return Note(template, tier, f"{label}: reply rejected (stated a number not in the facts or claimed a change was applied), template shown", False)
    return Note(text, tier, label, True)
