"""Shared LLM gateway client. Returns None when the gateway is absent or only has its
offline tier, so callers fall back to their own deterministic text. A 429 (the gateway's
per-visitor hourly or daily cap) comes back as tier "limit" so the page can say so."""

from __future__ import annotations

import json
import os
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
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            d = json.loads(r.read())
        tier = d.get("x_tier", "unknown")
        if tier == "offline":
            return None
        return Completion(d["choices"][0]["message"]["content"].strip(), tier,
                          d.get("x_label", ""), d.get("model", ""))
    except urllib.error.HTTPError as e:
        return Completion("", "limit", "", "") if e.code == 429 else None
    except (urllib.error.URLError, TimeoutError, KeyError, ValueError, OSError):
        return None
