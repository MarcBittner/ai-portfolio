"""Client for the shared OpenAI-compatible gateway (LLM_GATEWAY_URL). No gateway or a failed call returns (None, reason)."""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request


def enabled() -> bool:
    return bool(os.environ.get("LLM_GATEWAY_URL"))


def chat(system: str, prompt: str, max_tokens: int = 320) -> tuple[str | None, str]:
    base = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not base:
        return None, "no model gateway configured"
    req = urllib.request.Request(
        base + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": max_tokens}).encode(),
        headers={"content-type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=int(os.environ.get("LLM_TIMEOUT", "30"))) as r:  # noqa: S310
            d = json.loads(r.read())
        if d.get("x_tier") == "offline":
            return None, "model gateway is offline"
        return d["choices"][0]["message"]["content"].strip(), "ok"
    except (urllib.error.URLError, TimeoutError, KeyError, ValueError, OSError) as e:
        return None, f"model call failed: {type(e).__name__}"
