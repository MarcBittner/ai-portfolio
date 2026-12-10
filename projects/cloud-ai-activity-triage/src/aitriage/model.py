"""Calls through the shared LLM gateway. Failures return a dict with tier "error", never raise."""

import json
import os
import urllib.error
import urllib.request


def chat(system: str, prompt: str, max_tokens: int, visitor: str = "") -> dict | None:
    url = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not url:
        return None
    req = urllib.request.Request(
        url + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": max_tokens, "temperature": 0}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=float(os.environ.get("LLM_TIMEOUT", "40"))) as r:  # noqa: S310
            data = json.loads(r.read().decode())
        return {"text": data["choices"][0]["message"]["content"].strip(), "tier": data.get("x_tier", "unknown"), "model": data.get("model", "")}
    except urllib.error.HTTPError as exc:
        return {"error": f"model gateway busy or unavailable (HTTP {exc.code})", "tier": "error"}
    except (urllib.error.URLError, OSError, KeyError, ValueError) as exc:
        return {"error": f"model did not answer in time ({type(exc).__name__})", "tier": "error"}
