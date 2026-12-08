"""One call to the shared llm-gateway; the answer always carries its tier label."""

import json
import os
import urllib.error
import urllib.request

GATEWAY = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
TIMEOUT = float(os.environ.get("LLM_TIMEOUT", "100"))


def chat(system: str, prompt: str, visitor: str = "", max_tokens: int = 160) -> dict | None:
    """Return {text, tier, label} or None when the gateway is unset/unreachable/limited."""
    if not GATEWAY:
        return None
    req = urllib.request.Request(
        GATEWAY + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system},
                                      {"role": "user", "content": prompt}],
                         "max_tokens": max_tokens, "temperature": 0}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:  # noqa: S310 - configured URL
            d = json.loads(r.read())
        return {"text": d["choices"][0]["message"]["content"], "tier": d.get("x_tier", "unknown"),
                "label": d.get("x_label", "")}
    except (urllib.error.URLError, OSError, ValueError, KeyError):
        return None
