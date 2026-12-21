"""Shared free LLM gateway client. Callers keep a deterministic fallback and show the returned label."""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

DEFAULT_URL = "https://llm-gateway.demo.tanglement.ai"


class GatewayError(Exception):
    pass


def chat(system: str, prompt: str, visitor: str = "", max_tokens: int = 60, timeout: float = 25) -> tuple[str, str]:
    base = os.environ.get("LLM_GATEWAY_URL", DEFAULT_URL).rstrip("/")
    req = urllib.request.Request(
        base + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": max_tokens}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
    )
    try:
        with urllib.request.urlopen(req, timeout=float(os.environ.get("LLM_TIMEOUT", timeout))) as r:  # noqa: S310
            d = json.loads(r.read())
        tier = d.get("x_tier", "unknown")
        if tier == "offline":
            raise GatewayError("gateway answered from its offline tier")
        label = d.get("x_label") or tier
        return d["choices"][0]["message"]["content"], f"{tier}: {label}"
    except urllib.error.HTTPError as e:
        raise GatewayError(f"gateway HTTP {e.code}") from e
    except (urllib.error.URLError, TimeoutError, KeyError, ValueError, OSError) as e:
        raise GatewayError(f"gateway unreachable: {type(e).__name__}") from e
