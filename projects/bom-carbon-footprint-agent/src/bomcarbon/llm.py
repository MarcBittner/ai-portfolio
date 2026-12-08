"""Client for the shared free LLM gateway (OpenAI-compatible, stdlib only)."""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request


class LLMUnavailable(Exception):
    pass


def configured() -> bool:
    return bool(os.environ.get("LLM_GATEWAY_URL"))


def chat(system: str, prompt: str, visitor: str = "", max_tokens: int = 500) -> dict:
    base = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not base:
        raise LLMUnavailable("LLM_GATEWAY_URL is not set")
    req = urllib.request.Request(
        base + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system},
                                      {"role": "user", "content": prompt}],
                         "max_tokens": max_tokens}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor[:80]},
    )
    try:
        with urllib.request.urlopen(req, timeout=int(os.environ.get("LLM_TIMEOUT", "45"))) as r:
            d = json.loads(r.read())
        return {"text": d["choices"][0]["message"]["content"],
                "tier": d.get("x_tier", "unknown"), "label": d.get("x_label", "")}
    except urllib.error.HTTPError as e:
        if e.code == 429:
            raise LLMUnavailable("visitor limit reached on the free model, try again later") from e
        raise LLMUnavailable(f"gateway HTTP {e.code}") from e
    except (urllib.error.URLError, TimeoutError, KeyError, ValueError) as e:
        raise LLMUnavailable(f"gateway unreachable: {type(e).__name__}") from e
