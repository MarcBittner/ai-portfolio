"""Shared free LLM gateway client. Offline (no LLM_GATEWAY_URL or a failed call) returns None."""
from __future__ import annotations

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


class LimitReached(Exception):
    pass


def enabled() -> bool:
    return bool(os.environ.get("LLM_GATEWAY_URL"))


def chat(system: str, prompt: str, visitor: str = "", max_tokens: int = 400) -> Reply | None:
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
        with urllib.request.urlopen(req, timeout=int(os.environ.get("LLM_TIMEOUT", "45"))) as r:  # noqa: S310
            d = json.loads(r.read())
        if d.get("x_tier") == "offline":
            return None
        return Reply(d["choices"][0]["message"]["content"].strip(), d.get("x_tier", "?"), d.get("x_label", ""))
    except urllib.error.HTTPError as e:
        if e.code == 429:
            raise LimitReached from e
        return None
    except (urllib.error.URLError, TimeoutError, KeyError, ValueError, OSError):
        return None


def source_label(reply: Reply | None, rejected: bool = False, asked: bool = True) -> str:
    if reply is None:
        return "offline rules (model not asked)" if not asked else "offline rules (the shared model did not answer in time)"
    name = reply.label or ("small fallback model" if reply.tier in ("fallback", "offline") else "free hosted model")
    return f"offline rules (answer from {name} rejected by the validator)" if rejected else name
