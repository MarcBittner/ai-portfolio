"""Shared free-LLM gateway client. A missing or offline gateway returns None so every caller has a
deterministic path."""

import json
import os
import urllib.error
import urllib.request


def available() -> bool:
    return bool(os.environ.get("LLM_GATEWAY_URL"))


def chat(system: str, prompt: str, max_tokens: int = 160, visitor: str = "") -> dict | None:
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
    try:
        with urllib.request.urlopen(  # noqa: S310 - operator-set gateway URL
            req, timeout=float(os.environ.get("LLM_TIMEOUT", "100"))
        ) as resp:
            d = json.loads(resp.read().decode())
        if d.get("x_tier", "unknown") == "offline":
            return None
        return {"text": d["choices"][0]["message"]["content"] or "", "tier": d.get("x_tier", ""),
                "label": d.get("x_label") or d.get("model", "")}
    except (urllib.error.URLError, OSError, KeyError, IndexError, ValueError, TimeoutError):
        return None
