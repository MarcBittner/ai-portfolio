"""Calls to the shared OpenAI-compatible gateway. The caller validates every reply and keeps a deterministic answer."""

from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request

TIMEOUT = 45


def chat(system: str, prompt: str, max_tokens: int, visitor: str = "") -> tuple[str | None, str]:
    """Return (reply or None, label saying what happened)."""
    base = os.environ.get("LLM_GATEWAY_URL")
    if not base:
        return None, "no model configured"
    req = urllib.request.Request(
        base.rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}], "max_tokens": max_tokens}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor})
    try:
        for attempt in (0, 1):
            try:
                with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 - operator-set URL
                    body = json.loads(resp.read())
                break
            except urllib.error.HTTPError as exc:
                if exc.code != 429 or attempt:
                    raise
                time.sleep(min(float(exc.headers.get("Retry-After") or 10), 15))
        text = body["choices"][0]["message"]["content"].strip()
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, OSError):
        return None, "model busy or unreachable"
    label = str(body.get("x_label") or body.get("model") or "model")
    if body.get("x_tier") == "offline" or not text:
        return None, label
    return text, label


def numbers_grounded(reply: str, facts: str) -> bool:
    found = lambda s: {n.rstrip("0").rstrip(".") if "." in n else n for n in re.findall(r"\d+(?:\.\d+)?", s)}  # noqa: E731
    return len(reply) <= 700 and found(reply) <= found(facts)
