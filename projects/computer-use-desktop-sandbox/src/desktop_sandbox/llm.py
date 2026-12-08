"""Client for the shared free LLM gateway (OpenAI-compatible, stdlib only)."""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request


class GatewayError(Exception):
    pass


def configured() -> bool:
    return bool(os.environ.get("LLM_GATEWAY_URL"))


def chat(system: str, prompt: str, visitor: str = "", max_tokens: int = 500) -> tuple[str, str, str]:
    """Returns (text, tier, label). Raises GatewayError when unreachable or limited."""
    base = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not base:
        raise GatewayError("LLM_GATEWAY_URL not set")
    req = urllib.request.Request(
        base + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system},
                                      {"role": "user", "content": prompt}],
                         "max_tokens": max_tokens}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor[:64]},
    )
    try:
        with urllib.request.urlopen(req, timeout=45) as r:  # noqa: S310
            d = json.loads(r.read())
        return d["choices"][0]["message"]["content"], d.get("x_tier", "?"), d.get("x_label", "")
    except urllib.error.HTTPError as e:
        raise GatewayError(f"gateway HTTP {e.code}") from e
    except (urllib.error.URLError, TimeoutError, KeyError, ValueError, json.JSONDecodeError) as e:
        raise GatewayError(f"gateway unavailable: {type(e).__name__}") from e
