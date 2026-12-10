"""Gateway client. Every failure returns a reason so the page can label what wrote the text."""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request

TIMEOUT = 75
BUSY_RETRIES = 2
BUSY_WAIT = 10


def _post(system: str, user: str, max_tokens: int, visitor: str) -> dict:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                         "max_tokens": max_tokens}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 - operator-set URL
        return json.loads(resp.read())


def ask(system: str, user: str, max_tokens: int, visitor: str = "") -> dict:
    """Returns {text, tier, label}; text is None when no model answered."""
    if not os.environ.get("LLM_GATEWAY_URL"):
        return {"text": None, "tier": "offline", "label": "no model configured"}
    for attempt in range(BUSY_RETRIES + 1):
        try:
            body = _post(system, user, max_tokens, visitor)
            tier = str(body.get("x_tier", ""))
            if tier == "offline":
                return {"text": None, "tier": tier, "label": "gateway offline tier"}
            return {"text": body["choices"][0]["message"]["content"], "tier": tier, "label": str(body.get("x_label", ""))}
        except urllib.error.HTTPError as err:
            # "busy" is a full queue and clears; hourly and daily limits do not.
            if err.code == 429 and attempt < BUSY_RETRIES and b'"busy"' in err.read():
                time.sleep(BUSY_WAIT)
                continue
            why = "model busy or rate limited" if err.code == 429 else f"model gateway error {err.code}"
            return {"text": None, "tier": "offline", "label": why}
        except (urllib.error.URLError, TimeoutError, ValueError, KeyError, OSError):
            return {"text": None, "tier": "offline", "label": "model gateway unreachable"}
    raise AssertionError("unreachable")
