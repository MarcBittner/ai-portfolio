"""Shared-gateway client. The tier that answered is returned so the UI can label it."""

import json
import os
import urllib.request


class Unavailable(Exception):
    pass


def configured() -> bool:
    return bool(os.environ.get("LLM_GATEWAY_URL"))


def chat(system: str, prompt: str, visitor: str = "", timeout: float = 20.0) -> dict:
    if not configured():
        raise Unavailable("no model gateway configured")
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system},
                                      {"role": "user", "content": prompt}],
                         "max_tokens": 350, "temperature": 0}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            d = json.loads(r.read())
        text = d["choices"][0]["message"]["content"]
    except Exception as exc:
        raise Unavailable(type(exc).__name__) from exc
    if d.get("x_tier") == "offline":
        raise Unavailable("gateway is on its offline tier")
    return {"text": text, "tier": d.get("x_tier", "unknown"), "model": d.get("model", "")}
