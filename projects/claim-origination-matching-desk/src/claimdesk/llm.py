"""Shared-gateway client. Returns None when the gateway is absent, rate limited or on its offline tier."""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass


@dataclass
class Reply:
    text: str
    tier: str
    label: str
    model: str
    in_tokens: int
    out_tokens: int


def configured() -> bool:
    return bool(os.environ.get("LLM_GATEWAY_URL"))


def chat(system: str, user: str, max_tokens: int = 60, visitor: str = "") -> Reply | None:
    base = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not base:
        return None
    body = json.dumps({"messages": [{"role": "system", "content": system},
                                    {"role": "user", "content": user}],
                       "max_tokens": max_tokens}).encode()
    req = urllib.request.Request(base + "/v1/chat/completions", data=body,
                                 headers={"content-type": "application/json",
                                          "x-visitor-id": visitor})
    d = None
    for _ in range(int(os.environ.get("LLM_RETRIES", "4"))):
        try:
            with urllib.request.urlopen(req, timeout=int(os.environ.get("LLM_TIMEOUT", "60"))) as r:
                d = json.loads(r.read())
            break
        except urllib.error.HTTPError as e:
            if e.code != 429:
                return None
            try:
                wait = float(json.loads(e.read())["error"].get("retry_after", 10))
            except (ValueError, KeyError, TypeError):
                wait = 10.0
            time.sleep(min(wait, 10.0))
        except (urllib.error.URLError, TimeoutError, ValueError, OSError):
            return None
    if d is None:
        return None
    tier = d.get("x_tier", "unknown")
    text = (d.get("choices") or [{}])[0].get("message", {}).get("content") or ""
    if tier == "offline" or not text.strip():
        return None
    u = d.get("usage", {})
    return Reply(text.strip(), tier, d.get("x_label", ""), d.get("model", ""),
                 u.get("prompt_tokens", 0), u.get("completion_tokens", 0))
