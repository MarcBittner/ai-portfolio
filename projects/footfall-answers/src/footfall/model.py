"""OpenAI-compatible chat call. Returns None whenever a real model did not answer."""

import json
import os
import urllib.request


def chat(system: str, prompt: str, visitor: str = "", max_tokens: int = 350) -> tuple[str, str] | None:
    base = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not base:
        return None
    req = urllib.request.Request(
        base + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": max_tokens, "temperature": 0}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
    )
    try:
        with urllib.request.urlopen(req, timeout=12) as r:
            d = json.loads(r.read())
        if d.get("x_tier") == "offline":
            return None
        text = d["choices"][0]["message"]["content"].strip()
        return (text, str(d.get("x_label") or d.get("model") or "model")) if text else None
    except (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError):
        return None
