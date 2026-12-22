"""Client for a free LLM gateway. No URL or a failed call returns None."""
from __future__ import annotations

import json
import os
import urllib.request


def chat(system: str, prompt: str, visitor: str = "", max_tokens: int = 160) -> dict | None:
    base = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not base:
        return None
    req = urllib.request.Request(
        base + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system},
                                      {"role": "user", "content": prompt}],
                         "max_tokens": max_tokens}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor,
                 "user-agent": "hoa-accounting-assistant"},
    )
    try:
        with urllib.request.urlopen(req, timeout=int(os.environ.get("LLM_TIMEOUT", "20"))) as r:
            d = json.loads(r.read())
        if d.get("x_tier") == "offline":
            return None
        return {"text": d["choices"][0]["message"]["content"].strip(),
                "label": d.get("x_label") or d.get("x_tier") or "hosted model"}
    except (OSError, KeyError, ValueError, IndexError, AttributeError):
        return None
