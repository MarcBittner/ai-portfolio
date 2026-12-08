"""Shared-gateway client. The model explains and proposes; code decides whether either is accepted."""

import json
import os
import time
import urllib.error
import urllib.request

GATEWAY = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
TIMEOUT = float(os.environ.get("LLM_TIMEOUT", "90"))


BUSY_RETRIES = 4


def _busy(e) -> bool:
    try:
        return json.loads(e.read().decode()).get("error", {}).get("limit") == "busy"
    except ValueError:
        return False


class GatewayUnavailable(Exception):
    pass


def chat(system: str, prompt: str, max_tokens: int, visitor: str = "") -> tuple[str, str, str]:
    if not GATEWAY:
        raise GatewayUnavailable("no gateway configured")
    req = urllib.request.Request(
        GATEWAY + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system},
                                      {"role": "user", "content": prompt}],
                         "max_tokens": max_tokens}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
        method="POST",
    )
    d = None
    for attempt in range(BUSY_RETRIES + 1):
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as r:  # noqa: S310 - operator-set URL
                d = json.loads(r.read().decode())
            break
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < BUSY_RETRIES and _busy(e):
                time.sleep(min(float(e.headers.get("Retry-After", 10)), 10))
                continue
            raise GatewayUnavailable(
                f"gateway HTTP {e.code}" + (" (busy or visitor limit)" if e.code == 429 else "")) from e
        except (urllib.error.URLError, OSError, ValueError, TimeoutError) as e:
            raise GatewayUnavailable(type(e).__name__) from e
    tier = d.get("x_tier", "unknown")
    if tier == "offline":
        raise GatewayUnavailable("gateway answered from its offline tier (no model)")
    return d["choices"][0]["message"]["content"], tier, d.get("x_label") or d.get("model", "")


def parse_object(text: str) -> dict | None:
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end < start:
        return None
    try:
        obj = json.loads(text[start : end + 1])
    except ValueError:
        return None
    return obj if isinstance(obj, dict) else None
