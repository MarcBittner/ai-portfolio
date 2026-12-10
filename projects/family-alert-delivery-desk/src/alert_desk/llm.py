"""Shared-gateway client. The gateway answers from free models, then a small CPU
model, then a canned offline tier; the tier is returned so the UI can label it."""

from __future__ import annotations

import json
import os
import urllib.request


class GatewayUnavailable(Exception):
    pass


def chat(system: str, prompt: str, visitor: str = "", max_tokens: int = 160,
         timeout: float = 45.0) -> dict:
    url = os.environ.get("LLM_GATEWAY_URL")
    if not url:
        raise GatewayUnavailable("no model configured")
    req = urllib.request.Request(
        url.rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system},
                                      {"role": "user", "content": prompt}],
                         "max_tokens": max_tokens}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            d = json.loads(r.read())
        text = d["choices"][0]["message"]["content"]
    except Exception as exc:
        raise GatewayUnavailable(str(exc)) from exc
    if d.get("x_tier") == "offline":
        raise GatewayUnavailable("no model was available")
    return {"text": text, "tier": d.get("x_tier", "unknown"), "model": d.get("model", "")}
