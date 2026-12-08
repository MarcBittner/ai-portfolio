"""Client for the shared free LLM gateway (OpenAI-compatible). No key lives here.

Without LLM_GATEWAY_URL, or when the gateway only has its offline tier, the agent
answers from a deterministic template and says so."""

import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass


class GatewayUnavailable(Exception):
    pass


@dataclass
class Reply:
    text: str
    tier: str
    label: str


def configured() -> bool:
    return bool(os.environ.get("LLM_GATEWAY_URL"))


def _why(e: urllib.error.HTTPError) -> str:
    if e.code != 429:
        return f"HTTP {e.code}"
    try:
        limit = json.loads(e.read())["error"]["limit"]
    except (ValueError, KeyError, TypeError):
        limit = ""
    return "model is busy, try again shortly" if limit == "busy" else "visitor limit reached"


def chat(system: str, prompt: str, visitor: str = "", max_tokens: int = 120) -> Reply:
    base = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not base:
        raise GatewayUnavailable("LLM_GATEWAY_URL is not set")
    req = urllib.request.Request(
        base + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system},
                                      {"role": "user", "content": prompt}],
                         "max_tokens": max_tokens}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor})
    try:
        with urllib.request.urlopen(req, timeout=float(os.environ.get("LLM_TIMEOUT", "60"))) as r:
            d = json.loads(r.read())
        if d.get("x_tier") == "offline":
            raise GatewayUnavailable("gateway has no model reachable (offline tier)")
        return Reply(d["choices"][0]["message"]["content"].strip(),
                     d.get("x_tier", "unknown"), d.get("x_label", ""))
    except urllib.error.HTTPError as e:
        raise GatewayUnavailable(f"gateway {_why(e)}") from e
    except (urllib.error.URLError, TimeoutError, KeyError, IndexError,
            json.JSONDecodeError) as e:
        raise GatewayUnavailable(f"gateway failed: {e}") from e
