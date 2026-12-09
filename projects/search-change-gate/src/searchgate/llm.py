"""Shared free LLM gateway client. No gateway or a failed call returns None."""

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


def chat(system: str, prompt: str, visitor: str = "", max_tokens: int = 120) -> Reply | None:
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
        with urllib.request.urlopen(req, timeout=int(os.environ.get("LLM_TIMEOUT", "60"))) as r:  # noqa: S310
            d = json.loads(r.read())
        if d.get("x_tier") == "offline":
            return None
        return Reply(d["choices"][0]["message"]["content"].strip(), d.get("x_tier", "?"),
                     d.get("x_label", ""))
    except urllib.error.HTTPError as e:
        if e.code == 429:
            raise LimitReached from e
        return None
    except (urllib.error.URLError, TimeoutError, KeyError, ValueError, OSError):
        return None


def label(reply: Reply | None, rejected: bool = False) -> str:
    if rejected:
        return "offline rules (model reply rejected by the validator)"
    if reply is None:
        return "offline rules (the shared model was busy or unreachable)"
    if reply.tier in ("fallback", "offline"):
        return reply.label or "small fallback model"
    return reply.label or "free hosted model"


def parse_json(text: str) -> dict | None:
    a, b = text.find("{"), text.rfind("}")
    if a == -1 or b <= a:
        return None
    try:
        v = json.loads(text[a:b + 1])
    except ValueError:
        return None
    return v if isinstance(v, dict) else None
