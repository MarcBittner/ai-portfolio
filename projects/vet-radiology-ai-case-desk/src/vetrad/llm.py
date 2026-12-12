"""Shared free LLM gateway client. No gateway, a limit or a failed call returns None."""
from __future__ import annotations

import json
import logging
import os
import urllib.error
import urllib.request
from dataclasses import dataclass

log = logging.getLogger(__name__)


@dataclass
class Reply:
    text: str
    label: str


def chat(system: str, prompt: str, visitor: str = "", max_tokens: int = 100) -> Reply | None:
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
        with urllib.request.urlopen(req, timeout=int(os.environ.get("LLM_TIMEOUT", "45"))) as r:
            d = json.loads(r.read())
        tier = d.get("x_tier", "")
        if tier == "offline":
            return None
        label = d.get("x_label") or ("small fallback model" if tier == "fallback" else "free hosted model")
        return Reply(d["choices"][0]["message"]["content"].strip(), label)
    except (urllib.error.URLError, TimeoutError, KeyError, IndexError, ValueError, OSError) as e:
        log.warning("model gateway call failed: %s", e)
        return None
