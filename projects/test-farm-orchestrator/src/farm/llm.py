"""Shared LLM gateway client. Returns None when the gateway is absent or only has its
offline tier, so callers fall back to their own deterministic text."""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass


@dataclass
class Completion:
    text: str
    tier: str
    label: str
    model: str


def configured() -> bool:
    return bool(os.environ.get("LLM_GATEWAY_URL"))


def complete(system: str, prompt: str, visitor: str = "", max_tokens: int = 200,
             timeout: float = 110) -> Completion | None:
    base = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not base:
        return None
    req = urllib.request.Request(
        base + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system},
                                      {"role": "user", "content": prompt}],
                         "max_tokens": max_tokens}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
    )
    deadline = time.monotonic() + timeout
    while True:
        try:
            with urllib.request.urlopen(req, timeout=max(5, deadline - time.monotonic())) as r:
                d = json.loads(r.read())
            tier = d.get("x_tier", "unknown")
            if tier == "offline":
                return None
            return Completion(d["choices"][0]["message"]["content"].strip(), tier,
                              d.get("x_label", ""), d.get("model", ""))
        except urllib.error.HTTPError as e:
            wait = _retry_after(e)
            if wait is None or time.monotonic() + wait >= deadline:
                return None
            time.sleep(wait)
        except (urllib.error.URLError, TimeoutError, KeyError, ValueError, OSError):
            return None


def _retry_after(e: urllib.error.HTTPError) -> float | None:
    """Seconds to wait when the gateway says its CPU model is busy; None for any other error."""
    if e.code != 429:
        return None
    try:
        err = json.loads(e.read()).get("error", {})
    except (ValueError, OSError):
        return None
    if not err.get("retryable"):
        return None
    return float(err.get("retry_after", 10))
