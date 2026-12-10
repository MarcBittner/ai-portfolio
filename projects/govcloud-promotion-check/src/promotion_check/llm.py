"""Shared free LLM gateway client. Returns None when no model answered."""

import json
import os
import time
import urllib.error
import urllib.request


def chat(system, prompt, visitor="", max_tokens=160, timeout=90, retries=2, wait=10):
    base = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not base:
        return None, "offline", "no model gateway configured"
    body = json.dumps({"messages": [{"role": "system", "content": system},
                                    {"role": "user", "content": prompt}],
                       "max_tokens": max_tokens, "temperature": 0}).encode()
    req = urllib.request.Request(base + "/v1/chat/completions", data=body,
                                 headers={"content-type": "application/json",
                                          "x-visitor-id": visitor[:64]})
    for attempt in range(retries + 1):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = json.loads(resp.read())
            tier = data.get("x_tier", "unknown")
            if tier == "offline":
                return None, "offline", data.get("x_label", "gateway had no model available")
            return data["choices"][0]["message"]["content"], tier, data.get("x_label", tier)
        except urllib.error.HTTPError as exc:
            if exc.code not in (429, 502, 503):
                return None, "offline", f"gateway HTTP {exc.code}"
            if exc.code == 429 and b'"retryable"' not in exc.read():
                return None, "offline", "model allowance used up"
            failure = "model queue is full" if exc.code == 429 else "gateway restarting"
            if attempt < retries:
                time.sleep(wait)
        except (OSError, ValueError, KeyError, IndexError, TypeError) as exc:
            return None, "offline", f"gateway unreachable ({type(exc).__name__})"
    return None, "offline", f"{failure}, try again shortly"
