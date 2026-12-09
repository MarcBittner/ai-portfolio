"""Shared-gateway client. The gateway answers from free models, then a small CPU
model, then a canned offline tier; the tier is returned so the UI can label it."""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request


class GatewayUnavailable(Exception):
    pass


def configured() -> bool:
    return bool(os.environ.get("LLM_GATEWAY_URL"))


def chat(system: str, prompt: str, visitor: str = "", max_tokens: int = 200,
         timeout: float = 75.0) -> dict:
    if not configured():
        raise GatewayUnavailable("LLM_GATEWAY_URL not set")
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system},
                                       {"role": "user", "content": prompt}],
                         "max_tokens": max_tokens}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
    )
    deadline = time.monotonic() + timeout
    while True:
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                d = json.loads(r.read())
            text = d["choices"][0]["message"]["content"]
            break
        except urllib.error.HTTPError as exc:
            # A full model queue is retryable; a spent visitor allowance is not.
            if exc.code == 429 and b"retryable" in exc.read() and time.monotonic() + 10 < deadline:
                time.sleep(10)
                continue
            raise GatewayUnavailable(str(exc)) from exc
        except Exception as exc:
            raise GatewayUnavailable(str(exc)) from exc
    tier = d.get("x_tier", "unknown")
    if tier == "offline":
        raise GatewayUnavailable("gateway answered from its offline tier")
    return {"text": text, "tier": tier, "model": d.get("model", ""),
            "label": d.get("x_label", "")}
