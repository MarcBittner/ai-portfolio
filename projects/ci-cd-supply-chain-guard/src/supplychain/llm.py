"""Shared-gateway client. The answer always says which tier produced it."""

import json
import os
import time
import urllib.error
import urllib.request

TIMEOUT = float(os.environ.get("LLM_TIMEOUT", "100"))


def chat(system: str, prompt: str, visitor: str = "", max_tokens: int = 70) -> dict | None:
    """One call through the gateway, or None when it is unset, busy, rate-limited or on the offline tier."""
    url = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not url:
        return None
    req = urllib.request.Request(
        url + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system},
                                      {"role": "user", "content": prompt}],
                         "max_tokens": max_tokens, "temperature": 0}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor}, method="POST")
    t0 = time.perf_counter()
    for attempt in range(2):
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as r:  # noqa: S310 - operator-set URL
                d = json.loads(r.read())
            break
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt == 0:
                time.sleep(min(float(e.headers.get("Retry-After", "5")), 10))
                continue
            return None
        except (urllib.error.URLError, TimeoutError, OSError, ValueError):
            return None
    tier = d.get("x_tier", "unknown")
    if tier == "offline":
        return None
    return {"text": d["choices"][0]["message"]["content"].strip(), "tier": tier,
            "label": d.get("x_label", ""), "model": d.get("model", ""),
            "ms": round((time.perf_counter() - t0) * 1000)}
