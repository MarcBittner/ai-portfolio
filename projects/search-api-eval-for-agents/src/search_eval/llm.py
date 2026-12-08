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
    def __init__(self, busy: bool = False):
        super().__init__("busy" if busy else "limit")
        self.busy = busy

    @property
    def label(self) -> str:
        return "offline rules (shared model is busy, try again shortly)" if self.busy else "offline rules (free model limit reached)"


def _body(e: urllib.error.HTTPError) -> dict:
    try:
        return json.loads(e.read() or b"{}").get("error", {})
    except ValueError:
        return {}


def _busy(e: urllib.error.HTTPError) -> bool:
    if not hasattr(e, "_err"):
        e._err = _body(e)  # type: ignore[attr-defined]
    return e._err.get("limit") == "busy"  # type: ignore[attr-defined]


def _retry_after(e: urllib.error.HTTPError) -> int:
    return int(getattr(e, "_err", {}).get("retry_after", 5) or 5)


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
        try:
            r = urllib.request.urlopen(req, timeout=int(os.environ.get("LLM_TIMEOUT", "45")))  # noqa: S310
        except urllib.error.HTTPError as e:
            if e.code != 429 or not _busy(e):
                raise
            time.sleep(min(10, _retry_after(e)))
            r = urllib.request.urlopen(req, timeout=int(os.environ.get("LLM_TIMEOUT", "45")))  # noqa: S310
        with r:
            d = json.loads(r.read())
        if d.get("x_tier") == "offline":
            return None
        return Reply(d["choices"][0]["message"]["content"].strip(), d.get("x_tier", "?"), d.get("x_label", ""))
    except urllib.error.HTTPError as e:
        if e.code == 429:
            raise LimitReached(busy=_busy(e)) from e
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
