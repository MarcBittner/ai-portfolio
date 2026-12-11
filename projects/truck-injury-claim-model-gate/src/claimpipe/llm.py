"""Calls to the shared LLM gateway. Replies are suggestions; callers validate them."""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request

TIMEOUT = 45


def chat(system: str, user: str, max_tokens: int = 60, visitor: str = "") -> tuple[str, str]:
    """Returns (reply, label). An empty reply means no model answered and the label says why."""
    base = os.environ.get("LLM_GATEWAY_URL")
    if not base:
        return "", "offline: no gateway configured, rules used"
    req = urllib.request.Request(
        base.rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                         "max_tokens": max_tokens, "temperature": 0}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor})
    for attempt in (0, 1):
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 - operator-set URL
                body = json.loads(resp.read())
            text = body["choices"][0]["message"]["content"].strip()
            if body.get("x_tier") == "offline" or not text:
                return "", f"{body.get('x_label') or 'gateway offline tier'}: rules used"
            return text, str(body.get("x_label") or body.get("x_tier") or "model")
        except urllib.error.HTTPError as exc:
            if exc.code != 429 or attempt:
                return "", f"gateway HTTP {exc.code}: rules used"
            time.sleep(min(float(exc.headers.get("Retry-After") or 10), 12))
        except (urllib.error.URLError, TimeoutError, ValueError, KeyError, OSError):
            return "", "gateway unreachable: rules used"
    return "", "gateway busy: rules used"
