"""Free-model gateway client. Returns None when there is no model, so every caller has a rule path."""

import json
import os
import urllib.request


def available() -> bool:
    return bool(os.environ.get("LLM_GATEWAY_URL"))


def chat(system: str, prompt: str, max_tokens: int = 120, visitor: str = "") -> dict | None:
    base = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not base:
        return None
    req = urllib.request.Request(
        base + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}], "max_tokens": max_tokens, "temperature": 0}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
    )
    try:
        with urllib.request.urlopen(req, timeout=float(os.environ.get("LLM_TIMEOUT", "60"))) as resp:  # noqa: S310 - operator-set gateway URL
            d = json.loads(resp.read().decode())
        if d.get("x_tier") == "offline":
            return None
        return {"text": d["choices"][0]["message"]["content"] or "", "label": d.get("x_label") or d.get("model", "model"), "tier": d.get("x_tier", "")}
    except (OSError, KeyError, IndexError, ValueError, TypeError):
        return None
