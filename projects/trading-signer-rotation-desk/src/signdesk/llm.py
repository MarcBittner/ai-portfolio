from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request

OFFLINE = "offline rules (no model)"
ATTEMPTS = 3
TIMEOUT_S = 40
RETRY_S = 5


def _retryable(error: urllib.error.HTTPError) -> bool:
    try:
        return bool(json.loads(error.read())["error"].get("retryable"))
    except (OSError, KeyError, ValueError, AttributeError):
        return False


def ask(system: str, prompt: str, visitor: str, max_tokens: int) -> dict:
    """{"data": parsed JSON or None, "tier": ..., "label": ...}. Never raises."""
    base = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not base:
        return {"data": None, "tier": "offline", "label": OFFLINE}
    req = urllib.request.Request(
        base + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": max_tokens, "temperature": 0}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
    )
    for attempt in range(ATTEMPTS):
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT_S) as r:  # noqa: S310 - operator-set URL
                d = json.loads(r.read())
            text = d["choices"][0]["message"]["content"]
            break
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt + 1 < ATTEMPTS and _retryable(e):
                time.sleep(RETRY_S)
                continue
            return {"data": None, "tier": "offline", "label": f"{OFFLINE}: model {'busy' if e.code == 429 else f'HTTP {e.code}'}"}
        except (OSError, KeyError, ValueError, IndexError):
            return {"data": None, "tier": "offline", "label": f"{OFFLINE}: model unreachable"}
    tier = d.get("x_tier", "unknown")
    if tier == "offline":
        return {"data": None, "tier": "offline", "label": f"{OFFLINE}: gateway had no model"}
    return {"data": parse_json(text), "tier": tier, "label": d.get("x_label") or tier}


def parse_json(text: str) -> dict | None:
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return None
    try:
        out = json.loads(m.group(0))
    except ValueError:
        return None
    return out if isinstance(out, dict) else None
