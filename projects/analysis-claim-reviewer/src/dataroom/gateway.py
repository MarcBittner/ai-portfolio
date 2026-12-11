"""Client for the shared free LLM gateway. Every failure is reported, none is hidden."""

import contextlib
import json
import os
import time
import urllib.error
import urllib.request


class GatewayError(Exception):
    pass


def url() -> str:
    return os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")


def configured() -> bool:
    return bool(url())


def _once(req, timeout: float) -> dict:
    with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310
        return json.loads(r.read())


def chat(system: str, prompt: str, visitor: str = "", max_tokens: int = 350, timeout: float | None = None,
         busy_retries: int = 1) -> dict:
    if not configured():
        raise GatewayError("no gateway configured (offline mode)")
    body = json.dumps({"messages": [{"role": "system", "content": system},
                                    {"role": "user", "content": prompt}],
                       "max_tokens": max_tokens, "temperature": 0}).encode()
    req = urllib.request.Request(url() + "/v1/chat/completions", data=body,
                                 headers={"content-type": "application/json", "x-visitor-id": visitor})
    wait = timeout or float(os.environ.get("LLM_TIMEOUT", "60"))
    for attempt in range(busy_retries + 1):
        try:
            d = _once(req, wait)
            break
        except urllib.error.HTTPError as e:
            info = {}
            with contextlib.suppress(ValueError):
                info = json.loads(e.read()).get("error", {})
            if e.code == 429 and info.get("retryable") and attempt < busy_retries:
                time.sleep(min(float(info.get("retry_after", 10)), 10))
                continue
            if e.code == 429 and info.get("retryable"):
                raise GatewayError("the free model is busy right now; offline path shown") from e
            if e.code == 429:
                raise GatewayError("free model allowance used up for now; offline path shown") from e
            raise GatewayError(f"gateway HTTP {e.code}") from e
        except (urllib.error.URLError, TimeoutError, KeyError, ValueError) as e:
            raise GatewayError(f"gateway unavailable ({type(e).__name__})") from e
    tier = d.get("x_tier", "?")
    if tier == "offline":
        raise GatewayError("the gateway has no language model available right now (offline tier)")
    return {"text": d["choices"][0]["message"]["content"], "tier": tier, "label": d.get("x_label", tier)}


def first_json(text: str) -> dict | None:
    i = text.find("{")
    while i != -1:
        depth = 0
        for j in range(i, len(text)):
            depth += text[j] == "{"
            depth -= text[j] == "}"
            if depth == 0:
                try:
                    return json.loads(text[i:j + 1])
                except ValueError:
                    break
        i = text.find("{", i + 1)
    return None
