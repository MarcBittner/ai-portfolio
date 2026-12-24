"""Client for an OpenAI-compatible chat address."""
from __future__ import annotations

import http.client
import json
import os
import urllib.request


class Unavailable(RuntimeError):
    pass


def configured() -> bool:
    return bool(os.environ.get("LLM_GATEWAY_URL"))


def gateway(system: str, prompt: str, visitor: str) -> tuple[str, str]:
    body = {"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
            "max_tokens": 400, "temperature": 0}
    if os.environ.get("LLM_MODEL"):
        body["model"] = os.environ["LLM_MODEL"]
    headers = {"content-type": "application/json", "x-visitor-id": visitor[:64]}
    if os.environ.get("LLM_API_KEY"):
        headers["authorization"] = "Bearer " + os.environ["LLM_API_KEY"]
    try:
        req = urllib.request.Request(os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
                                     data=json.dumps(body).encode(), headers=headers)
        with urllib.request.urlopen(req, timeout=float(os.environ.get("LLM_TIMEOUT", "25"))) as r:
            d = json.load(r)
        if d.get("x_tier") == "offline":
            raise Unavailable("the gateway has no model")
        return d["choices"][0]["message"]["content"], d.get("x_label") or d.get("model") or "language model"
    except (OSError, http.client.HTTPException, ValueError, KeyError, IndexError, TypeError, AttributeError) as e:
        raise Unavailable(type(e).__name__) from e

