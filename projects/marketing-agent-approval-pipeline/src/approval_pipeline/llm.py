"""Shared gateway client with an honest tier label. Offline text is produced by the callers."""

import json
import os
import urllib.error
import urllib.request

TIMEOUT = float(os.environ.get("LLM_TIMEOUT", "25"))


class GatewayUnavailable(Exception):
    pass


def gateway_url() -> str:
    return os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")


def chat(system: str, prompt: str, visitor: str = "", max_tokens: int = 120, timeout: float = TIMEOUT) -> tuple[str, dict]:
    """Return (text, tier info). Raises GatewayUnavailable when no model answered."""
    base = gateway_url()
    if not base:
        raise GatewayUnavailable("LLM_GATEWAY_URL not set")
    req = urllib.request.Request(
        base + "/v1/chat/completions",
        data=json.dumps({
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
            "max_tokens": max_tokens,
        }).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310 - operator-set URL
            data = json.loads(resp.read().decode())
    except urllib.error.HTTPError as exc:
        raise GatewayUnavailable(f"gateway HTTP {exc.code}") from exc
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
        raise GatewayUnavailable(str(exc)) from exc
    tier = data.get("x_tier", "unknown")
    if tier == "offline":
        raise GatewayUnavailable("gateway answered from its offline tier")
    text = data["choices"][0]["message"]["content"].strip()
    return text, {"tier": tier, "model": data.get("model", ""), "label": data.get("x_label", "")}
