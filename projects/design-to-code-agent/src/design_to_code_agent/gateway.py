"""Client for the shared LLM gateway (OpenAI-compatible, labelled tiers)."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass

DEFAULT_URL = "https://llm-gateway.demo.tanglement.ai"


class GatewayError(RuntimeError):
    pass


@dataclass
class Reply:
    text: str
    tier: str
    label: str


def enabled() -> bool:
    return os.environ.get("DESIGN_PLANNER", "auto") != "rules"


def chat(system: str, prompt: str, visitor: str, max_tokens: int = 500) -> Reply:
    base = os.environ.get("LLM_GATEWAY_URL", DEFAULT_URL).rstrip("/")
    req = urllib.request.Request(
        base + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system},
                                      {"role": "user", "content": prompt}],
                         "max_tokens": max_tokens, "temperature": 0}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
    )
    try:
        with urllib.request.urlopen(req, timeout=100) as r:
            d = json.loads(r.read())
        return Reply(d["choices"][0]["message"]["content"], d.get("x_tier", "unknown"), d.get("x_label", ""))
    except urllib.error.HTTPError as e:
        raise GatewayError("visitor limit reached" if e.code == 429 else f"HTTP {e.code}") from e
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError) as e:
        raise GatewayError(type(e).__name__) from e
