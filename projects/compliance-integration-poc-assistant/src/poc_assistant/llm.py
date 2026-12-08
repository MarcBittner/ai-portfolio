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
    def __init__(self, kind: str = "limit") -> None:
        super().__init__(kind)
        self.kind = kind

    @property
    def label(self) -> str:
        return "offline rules (free model busy, try again in a minute)" if self.kind == "busy" else "offline rules (free model limit reached)"


def enabled() -> bool:
    return bool(os.environ.get("LLM_GATEWAY_URL"))


def chat(system: str, prompt: str, visitor: str = "", max_tokens: int = 400, _tries: int = 3) -> Reply | None:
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
    try:
        with urllib.request.urlopen(req, timeout=int(os.environ.get("LLM_TIMEOUT", "110"))) as r:  # noqa: S310
            d = json.loads(r.read())
        if d.get("x_tier") == "offline":
            return None
        return Reply(
            d["choices"][0]["message"]["content"].strip(),
            d.get("x_tier", "?"),
            d.get("x_label", ""),
        )
    except urllib.error.HTTPError as e:
        if e.code == 429:
            try:
                err = json.loads(e.read()).get("error", {})
            except (ValueError, OSError):
                err = {}
            if err.get("limit") == "busy":
                if _tries > 1:
                    time.sleep(min(float(err.get("retry_after", 5)), 10))
                    return chat(system, prompt, visitor, max_tokens, _tries - 1)
                raise LimitReached("busy") from e
            raise LimitReached from e
        return None
    except (urllib.error.URLError, TimeoutError, KeyError, ValueError, OSError):
        return None


def source_label(reply: Reply | None, used_fallback: bool = False) -> str:
    if used_fallback:
        return "offline rules (model output rejected by validator)"
    if reply is None:
        return "offline rules (no model answered)"
    if reply.tier in ("fallback", "offline"):
        return reply.label or "small fallback model"
    return reply.label or "free hosted model"
