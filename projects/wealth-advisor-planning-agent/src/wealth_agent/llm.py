"""Shared-gateway client. Reports the tier that answered so the page can label it."""
from __future__ import annotations

import json
import os
import time
import urllib.request


class LLMUnavailable(Exception):
    pass


def chat(system: str, user: str, max_tokens: int, visitor: str = "") -> dict:
    base = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not base:
        raise LLMUnavailable("no gateway configured")
    body = json.dumps({"messages": [{"role": "system", "content": system},
                                    {"role": "user", "content": user}],
                       "max_tokens": max_tokens, "temperature": 0}).encode()
    req = urllib.request.Request(base + "/v1/chat/completions", data=body,
                                 headers={"content-type": "application/json", "x-visitor-id": visitor})
    t0 = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=float(os.environ.get("LLM_TIMEOUT", "45"))) as r:
            d = json.loads(r.read())
    except Exception as exc:
        raise LLMUnavailable(str(exc)[:80]) from exc
    tier = d.get("x_tier", "unknown")
    if tier == "offline":
        raise LLMUnavailable("gateway answered from its offline tier")
    usage = d.get("usage", {})
    return {"text": d["choices"][0]["message"]["content"].strip(), "tier": tier,
            "model": d.get("model", ""), "label": d.get("x_label", ""),
            "ms": round((time.monotonic() - t0) * 1000),
            "tokens": usage.get("prompt_tokens", 0) + usage.get("completion_tokens", 0)}
