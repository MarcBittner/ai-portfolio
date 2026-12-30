"""Shared free model gateway client. Callers keep a rule-built draft for when it does not answer."""
import json
import os
import urllib.error
import urllib.request

DEFAULT_URL = "https://llm-gateway.demo.tanglement.ai"


class GatewayError(Exception):
    pass


def chat(system: str, prompt: str, visitor: str = "", max_tokens: int = 500) -> tuple[str, str]:
    base = os.environ.get("LLM_GATEWAY_URL", DEFAULT_URL).rstrip("/")
    if base in ("", "off"):
        raise GatewayError("model switched off")
    req = urllib.request.Request(
        base + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": max_tokens}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
    )
    try:
        with urllib.request.urlopen(req, timeout=float(os.environ.get("LLM_TIMEOUT", "25"))) as r:  # noqa: S310
            d = json.loads(r.read())
        tier = d.get("x_tier", "unknown")
        if tier == "offline":
            raise GatewayError("no model was available")
        return d["choices"][0]["message"]["content"], d.get("x_label") or tier
    except urllib.error.HTTPError as e:
        raise GatewayError(f"gateway HTTP {e.code}") from e
    except (urllib.error.URLError, KeyError, IndexError, ValueError, OSError) as e:
        raise GatewayError(f"gateway unreachable ({type(e).__name__})") from e
