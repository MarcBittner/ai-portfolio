"""Shared-gateway client."""

import json
import os
import urllib.error
import urllib.request

GATEWAY = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
TIMEOUT = float(os.environ.get("LLM_TIMEOUT", "90"))


class GatewayUnavailable(Exception):
    pass


def chat(system: str, prompt: str, max_tokens: int, visitor: str = "") -> tuple[str, str, str]:
    if not GATEWAY:
        raise GatewayUnavailable("no model configured")
    req = urllib.request.Request(
        GATEWAY + "/v1/chat/completions",
        data=json.dumps({
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
            "max_tokens": max_tokens,
            "temperature": 0,
        }).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:  # noqa: S310 - operator-set URL
            d = json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        raise GatewayUnavailable(
            f"model HTTP {e.code}" + (" (busy)" if e.code == 429 else "")) from e
    except (urllib.error.URLError, OSError, ValueError, TimeoutError) as e:
        raise GatewayUnavailable(type(e).__name__) from e
    tier = d.get("x_tier", "unknown")
    if tier == "offline":
        raise GatewayUnavailable("no model was available")
    return d["choices"][0]["message"]["content"], tier, d.get("x_label") or d.get("model", "model")


def parse_object(text: str) -> dict | None:
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end < start:
        return None
    try:
        out = json.loads(text[start : end + 1])
    except ValueError:
        return None
    return out if isinstance(out, dict) else None
