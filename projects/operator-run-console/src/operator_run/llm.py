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
         timeout: float = 90.0, budget: float = 90.0) -> dict:
    if not configured():
        raise GatewayUnavailable("LLM_GATEWAY_URL not set")
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system},
                                       {"role": "user", "content": prompt}],
                         "max_tokens": max_tokens}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
    )
    d = None
    deadline = time.monotonic() + budget
    for attempt in range(4):
        try:
            left = max(1.0, min(timeout, deadline - time.monotonic()))
            with urllib.request.urlopen(req, timeout=left) as r:
                d = json.loads(r.read())
            break
        except urllib.error.HTTPError as exc:
            wait = min(float(exc.headers.get("Retry-After", 10)), 15)
            if exc.code == 429 and attempt < 3 and time.monotonic() + wait < deadline:
                time.sleep(wait)
                continue
            raise GatewayUnavailable(f"gateway HTTP {exc.code}") from exc
        except Exception as exc:
            raise GatewayUnavailable(str(exc)) from exc
    try:
        text = d["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise GatewayUnavailable("unexpected gateway reply") from exc
    tier = d.get("x_tier", "unknown")
    if tier == "offline":
        raise GatewayUnavailable("gateway answered from its offline tier")
    return {"text": text, "tier": tier, "model": d.get("model", ""),
            "label": d.get("x_label", "")}
