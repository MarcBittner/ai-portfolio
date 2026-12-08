"""Shared free LLM gateway client. Offline (no LLM_GATEWAY_URL or a failed call) returns None."""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass

BUSY_RETRIES = 2


@dataclass
class Reply:
    text: str
    tier: str
    label: str


class LimitReached(Exception):
    def __init__(self, limit: str = "visitor") -> None:
        super().__init__(limit)
        self.limit = limit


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
    for attempt in range(BUSY_RETRIES + 1):
        try:
            with urllib.request.urlopen(req, timeout=int(os.environ.get("LLM_TIMEOUT", "100"))) as r:  # noqa: S310
                d = json.loads(r.read())
            if d.get("x_tier") == "offline":
                return None
            return Reply(d["choices"][0]["message"]["content"].strip(), d.get("x_tier", "?"), d.get("x_label", ""))
        except urllib.error.HTTPError as e:
            if e.code != 429:
                return None
            try:
                err = json.loads(e.read()).get("error", {})
            except ValueError:
                err = {}
            if err.get("limit") != "busy":
                raise LimitReached(err.get("limit", "visitor")) from e
            if attempt == BUSY_RETRIES:
                raise LimitReached("busy") from e
            time.sleep(min(int(err.get("retry_after", 10)), 15))
        except (urllib.error.URLError, TimeoutError, KeyError, ValueError, OSError):
            return None
    return None


def source_label(reply: Reply | None, used_fallback: bool = False) -> str:
    if used_fallback:
        return "offline rules (model output rejected by validator)"
    if reply is None:
        return "offline rules (no model answered)"
    if reply.tier in ("fallback", "offline"):
        return reply.label or "small fallback model"
    return reply.label or "free hosted model"
