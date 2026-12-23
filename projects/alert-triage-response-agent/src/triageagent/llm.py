"""Shared-gateway client. Returns the tier that answered so the UI can label it."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass


@dataclass
class Answer:
    text: str
    tier: str
    label: str
    tokens_in: int
    tokens_out: int


class LLMUnavailable(Exception):
    pass


def configured() -> bool:
    return bool(os.environ.get("LLM_GATEWAY_URL"))


def chat(system: str, prompt: str, visitor: str = "", max_tokens: int = 60,
         timeout: float = 45) -> Answer:
    base = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not base:
        raise LLMUnavailable("LLM_GATEWAY_URL not set")
    req = urllib.request.Request(
        base + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system},
                                      {"role": "user", "content": prompt}],
                         "max_tokens": max_tokens}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
        method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310 - operator-set URL
            data = json.loads(resp.read().decode())
    except urllib.error.HTTPError as exc:
        raise LLMUnavailable("rate limited" if exc.code == 429 else f"gateway HTTP {exc.code}") from exc
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
        raise LLMUnavailable("the model gateway did not respond") from exc
    tier = data.get("x_tier", "unknown")
    if tier == "offline":
        raise LLMUnavailable("gateway answered from its offline tier")
    usage = data.get("usage", {})
    return Answer(data["choices"][0]["message"]["content"], tier,
                  data.get("x_label") or data.get("model", ""),
                  usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0))
