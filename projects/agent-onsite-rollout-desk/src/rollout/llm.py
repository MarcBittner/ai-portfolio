"""Shared free-LLM gateway client. Offline (no gateway, or its offline tier) returns None
so every caller has a deterministic path."""

import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass


@dataclass
class Reply:
    text: str
    tier: str
    label: str
    tok_in: int
    tok_out: int


def available() -> bool:
    return bool(os.environ.get("LLM_GATEWAY_URL"))


def chat(system: str, prompt: str, max_tokens: int = 120,
         visitor: str = "") -> Reply | None:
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
            req, timeout=float(os.environ.get("LLM_TIMEOUT", "25"))
        ) as resp:
            d = json.loads(resp.read().decode())
        tier = d.get("x_tier", "unknown")
        if tier == "offline":
            return None
        usage = d.get("usage") or {}
        return Reply(d["choices"][0]["message"]["content"] or "", tier,
                     d.get("x_label") or d.get("model", ""),
                     usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0))
    except (urllib.error.URLError, OSError, KeyError, IndexError, ValueError,
            TimeoutError):
        return None
