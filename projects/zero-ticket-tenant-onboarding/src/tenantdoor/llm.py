"""Calls to the shared LLM gateway. Every caller has a deterministic answer to fall back on."""

from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request

TIMEOUT = 120
BUSY_RETRIES, BUSY_WAIT = 1, 5


def chat(system: str, prompt: str, max_tokens: int, visitor: str = "") -> tuple[str, str, str]:
    """(reply, tier, label). Reply is empty whenever no model answered."""
    base = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not base:
        return "", "offline", "no gateway configured: deterministic result"
    req = urllib.request.Request(
        base + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system},
                                      {"role": "user", "content": prompt}],
                         "max_tokens": max_tokens, "temperature": 0}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor})
    for attempt in range(BUSY_RETRIES + 1):
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 - operator-set URL
                body = json.loads(resp.read())
            text = body["choices"][0]["message"]["content"].strip()
            break
        except urllib.error.HTTPError as exc:
            if exc.code != 429:
                return "", "offline", "gateway error: deterministic result"
            if attempt == BUSY_RETRIES:
                return "", "offline", "model busy or visitor limit reached: deterministic result"
            time.sleep(BUSY_WAIT)
        except (OSError, ValueError, KeyError, IndexError):
            return "", "offline", "gateway unavailable: deterministic result"
    tier = str(body.get("x_tier", ""))
    label = str(body.get("x_label", "")) or tier
    if tier == "offline":
        return "", "offline", label
    return text, tier, label


def numbers(text: str) -> set[float]:
    return {float(x) for x in re.findall(r"\d+(?:\.\d+)?", text.replace(",", ""))}


def grounded(reply: str, facts: str) -> bool:
    return bool(reply.strip()) and len(reply) <= 700 and numbers(reply) <= numbers(facts)
