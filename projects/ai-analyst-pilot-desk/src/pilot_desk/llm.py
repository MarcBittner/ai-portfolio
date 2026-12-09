"""Shared free LLM gateway client. No gateway, a busy lane or a spent allowance all return None."""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass


@dataclass
class Reply:
    text: str
    tier: str
    label: str


def enabled() -> bool:
    return bool(os.environ.get("LLM_GATEWAY_URL"))


def _retryable(error: urllib.error.HTTPError) -> bool:
    try:
        return bool(json.loads(error.read())["error"].get("retryable"))
    except (ValueError, KeyError, TypeError, AttributeError, OSError):
        return False


def chat(system: str, prompt: str, visitor: str = "", max_tokens: int = 400) -> Reply | None:
    base = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not base:
        return None
    req = urllib.request.Request(
        base + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system},
                                      {"role": "user", "content": prompt}],
                         "max_tokens": max_tokens, "temperature": 0}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
    )
    # One overall budget: a visitor should get the rules answer rather than watch a queue.
    deadline = time.monotonic() + float(os.environ.get("LLM_TIMEOUT", "40"))
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=max(1.0, deadline - time.monotonic())) as r:  # noqa: S310
                d = json.loads(r.read())
            if d.get("x_tier") == "offline":
                return None
            return Reply(d["choices"][0]["message"]["content"].strip(), d.get("x_tier", "?"), d.get("x_label", ""))
        except urllib.error.HTTPError as e:
            if e.code != 429 or attempt == 2 or time.monotonic() + 8 > deadline or not _retryable(e):
                return None
            time.sleep(float(os.environ.get("LLM_RETRY_WAIT", "6")))
        except (urllib.error.URLError, TimeoutError, KeyError, ValueError, OSError):
            return None
    return None


def source_label(reply: Reply | None, used_fallback: bool = False) -> str:
    if used_fallback:
        return "offline rules (model output rejected by validator)"
    if reply is None:
        return "offline rules (model busy or unavailable)"
    if reply.tier == "fallback":
        return reply.label or "small fallback model"
    return reply.label or "free hosted model"
