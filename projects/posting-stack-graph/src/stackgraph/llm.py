"""Model calls through the shared LLM gateway. The model proposes; extract.verify() decides."""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request

TIMEOUT = 60
RETRIES = 2


def enabled() -> bool:
    return bool(os.environ.get("LLM_GATEWAY_URL"))


def call(system: str, user: str, max_tokens: int, visitor: str = "") -> tuple[str, str, str]:
    url = os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions"
    req = urllib.request.Request(
        url, data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                              "max_tokens": max_tokens, "temperature": 0}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor})
    for attempt in range(RETRIES + 1):
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 - operator-set URL
                body = json.loads(resp.read())
            break
        except urllib.error.HTTPError as e:
            if e.code != 429 or attempt == RETRIES:
                raise
            time.sleep(min(float(e.headers.get("Retry-After", "5") or 5), 10))
    return (body["choices"][0]["message"]["content"].strip(), str(body.get("x_tier", "")), str(body.get("x_label", "")))
