"""Shared gateway client with an honest tier label. Callers supply the offline text."""

import json
import os
import time
import urllib.error
import urllib.request

TIMEOUT = float(os.environ.get("LLM_TIMEOUT", "40"))


class GatewayUnavailable(Exception):
    pass


def chat(system: str, prompt: str, visitor: str = "", max_tokens: int = 60) -> tuple[str, dict]:
    base = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not base:
        raise GatewayUnavailable("LLM_GATEWAY_URL not set")
    req = urllib.request.Request(
        base + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": max_tokens}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
        method="POST",
    )
    data = None
    for attempt in (0, 1):
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 - operator-set URL
                data = json.loads(resp.read().decode())
            break
        except urllib.error.HTTPError as exc:
            retry = exc.headers.get("Retry-After") if exc.code == 429 else None
            if attempt == 0 and retry and retry.isdigit() and int(retry) <= 12:
                time.sleep(int(retry))
                continue
            raise GatewayUnavailable(f"gateway HTTP {exc.code}") from exc
        except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
            raise GatewayUnavailable(str(exc)) from exc
    tier = data.get("x_tier", "unknown")
    if tier == "offline":
        raise GatewayUnavailable("gateway answered from its offline tier")
    text = data["choices"][0]["message"]["content"].strip()
    return text, {"tier": tier, "model": data.get("model", ""), "label": data.get("x_label", "")}
