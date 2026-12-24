"""Calls through the shared LLM gateway. Failures return a dict with tier "error", never raise."""

import http.client
import json
import os
import time
import urllib.error
import urllib.request


def gateway_url() -> str:
    return os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")


def _retryable(exc: urllib.error.HTTPError) -> bool:
    try:
        return bool(json.loads(exc.read()).get("error", {}).get("retryable"))
    except (ValueError, AttributeError):
        return False


def chat(system: str, prompt: str, max_tokens: int, visitor: str = "", retried: bool = False) -> dict | None:
    url = gateway_url()
    if not url:
        return None
    req = urllib.request.Request(
        url + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": max_tokens, "temperature": 0}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=float(os.environ.get("LLM_TIMEOUT", "55"))) as r:  # noqa: S310
            data = json.loads(r.read().decode())
        return {"text": data["choices"][0]["message"]["content"].strip(), "tier": data.get("x_tier", "unknown"),
                "model": data.get("model", ""), "label": data.get("x_label", "")}
    except urllib.error.HTTPError as exc:
        if exc.code == 429 and not retried and _retryable(exc):
            wait = exc.headers.get("Retry-After", "5")
            time.sleep(min(int(wait), 10) if wait.isdigit() else 5)
            return chat(system, prompt, max_tokens, visitor, retried=True)
        return {"error": f"gateway HTTP {exc.code}", "tier": "error"}
    except (OSError, LookupError, ValueError, TypeError, AttributeError, http.client.HTTPException) as exc:
        return {"error": type(exc).__name__, "tier": "error"}
