"""Shared gateway client. Returns the tier so the UI can label what answered."""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request

URL = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
TIMEOUT = float(os.environ.get("LLM_TIMEOUT", "90"))
RETRIES = 3


class GatewayError(RuntimeError):
    pass


def configured() -> bool:
    return bool(URL)


def chat(system: str, prompt: str, visitor: str = "", max_tokens: int = 350) -> tuple[str, str, str]:
    """(text, tier, label). Raises GatewayError when the gateway is unset or unreachable."""
    if not URL:
        raise GatewayError("LLM_GATEWAY_URL is not set")
    body = json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                       "max_tokens": max_tokens}).encode()
    for attempt in range(RETRIES):
        req = urllib.request.Request(URL + "/v1/chat/completions", data=body, method="POST",
                                     headers={"content-type": "application/json", "x-visitor-id": visitor})
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as r:  # noqa: S310 - operator-set URL
                d = json.loads(r.read().decode())
            return d["choices"][0]["message"]["content"], d.get("x_tier", "unknown"), d.get("x_label") or d.get("model", "")
        except urllib.error.HTTPError as e:
            limit = _limit(e)
            if e.code == 429 and limit == "busy" and attempt < RETRIES - 1:
                time.sleep(10)
                continue
            if e.code == 429:
                what = "the gateway is busy" if limit == "busy" else "the free model allowance for this visitor is used up"
                raise GatewayError(f"{what} (HTTP 429); try again in a minute") from e
            raise GatewayError(f"HTTP {e.code}") from e
        except Exception as e:
            raise GatewayError(str(e)[:200]) from e
    raise GatewayError("gateway did not answer")


def _limit(e: urllib.error.HTTPError) -> str:
    try:
        return json.loads(e.read().decode())["error"]["limit"]
    except Exception:
        return ""
