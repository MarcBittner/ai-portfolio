"""Shared free LLM gateway client. Offline (no LLM_GATEWAY_URL or a failed call) returns None."""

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


class LimitReached(Exception):
    pass


# Above the gateway's own worst case: 35 s queue plus 90 s generation.
TIMEOUT_S = 150


def enabled() -> bool:
    return bool(os.environ.get("LLM_GATEWAY_URL"))


def chat(system: str, prompt: str, visitor: str = "", max_tokens: int = 400) -> Reply | None:
    base = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not base:
        return None
    req = urllib.request.Request(
        base + "/v1/chat/completions",
        data=json.dumps(
            {
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": prompt},
                ],
                "max_tokens": max_tokens,
            }
        ).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
    )
    for attempt in (1, 2, 3):
        try:
            with urllib.request.urlopen(req, timeout=int(os.environ.get("LLM_TIMEOUT", TIMEOUT_S))) as r:  # noqa: S310
                d = json.loads(r.read())
            break
        except urllib.error.HTTPError as e:
            body = e.read().decode(errors="replace")
            if e.code != 429:
                return None
            if '"hourly"' in body or '"daily"' in body:
                raise LimitReached from e
            if attempt == 3:
                return None
            time.sleep(min(int(e.headers.get("Retry-After", "5") or 5), 10))
        except (urllib.error.URLError, TimeoutError, OSError):
            return None
    try:
        if d.get("x_tier") == "offline":
            return None
        return Reply(
            d["choices"][0]["message"]["content"].strip(),
            d.get("x_tier", "?"),
            d.get("x_label", ""),
        )
    except (KeyError, ValueError, AttributeError):
        return None


def source_label(reply: Reply | None, used_fallback: bool = False) -> str:
    if used_fallback:
        return "offline rules (model output rejected by validator)"
    if reply is None:
        return "offline rules (no model answered)"
    if reply.tier in ("fallback", "offline"):
        return reply.label or "small fallback model"
    return reply.label or "free hosted model"
