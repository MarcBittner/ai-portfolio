"""Shared-gateway client. Returns the tier that answered so the UI can label it."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request


class LLMUnavailable(Exception):
    pass


class RateLimited(LLMUnavailable):
    pass


def gateway_url() -> str:
    return os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")


def chat(system: str, prompt: str, visitor: str = "", max_tokens: int = 60) -> tuple[str, str, str]:
    base = gateway_url()
    if not base:
        raise LLMUnavailable("LLM_GATEWAY_URL not set")
    req = urllib.request.Request(
        base + "/v1/chat/completions",
        data=json.dumps({
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
            "max_tokens": max_tokens, "temperature": 0,
        }).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
    )
    try:
        with urllib.request.urlopen(req, timeout=float(os.environ.get("LLM_TIMEOUT", "60"))) as r:
            d = json.loads(r.read())
    except urllib.error.HTTPError as exc:
        if exc.code == 429:
            raise RateLimited("rate limited") from exc
        raise LLMUnavailable(f"gateway HTTP {exc.code}") from exc
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
        raise LLMUnavailable(str(exc)) from exc
    try:
        return (d["choices"][0]["message"]["content"].strip(),
                d.get("x_tier", "unknown"), d.get("x_label", ""))
    except (KeyError, IndexError, AttributeError) as exc:
        raise LLMUnavailable("malformed gateway reply") from exc
