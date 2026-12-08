"""Shared-gateway client (OpenAI-compatible). No provider keys live in this app."""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request

TIMEOUT = 75


class GatewayError(Exception):
    pass


def configured() -> bool:
    return bool(os.environ.get("LLM_GATEWAY_URL"))


def chat(system: str, prompt: str, visitor: str = "", max_tokens: int = 130) -> dict:
    url = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not url:
        raise GatewayError("LLM_GATEWAY_URL is not set")
    req = urllib.request.Request(
        url + "/v1/chat/completions",
        data=json.dumps({
            "messages": [{"role": "system", "content": system},
                         {"role": "user", "content": prompt}],
            "max_tokens": max_tokens,
            "temperature": 0,
        }).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
    )
    d = None
    for attempt in (1, 2, 3):
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
                d = json.loads(r.read())
            break
        except urllib.error.HTTPError as e:
            body = e.read().decode(errors="replace")
            if e.code == 429 and ('"hourly"' in body or '"daily"' in body):
                raise GatewayError("visitor allowance used, try again later") from e
            if e.code == 429 and attempt < 3:
                time.sleep(min(int(e.headers.get("Retry-After", "5") or 5), 10))
                continue
            raise GatewayError(f"gateway busy or failing (HTTP {e.code})") from e
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as e:
            raise GatewayError(f"gateway unreachable: {e}") from e
    return {
        "text": d["choices"][0]["message"]["content"].strip(),
        "tier": d.get("x_tier", "unknown"),
        "label": d.get("x_label", ""),
    }
