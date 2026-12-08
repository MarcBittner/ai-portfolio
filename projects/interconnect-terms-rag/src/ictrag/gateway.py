"""Client for the shared free LLM gateway. Every failure is reported, none is hidden."""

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


def chat(system: str, prompt: str, visitor: str = "", max_tokens: int = 350, timeout: float | None = None) -> dict:
    if not configured():
        raise GatewayError("no gateway configured (offline mode)")
    body = json.dumps({"messages": [{"role": "system", "content": system},
                                    {"role": "user", "content": prompt}],
                       "max_tokens": max_tokens, "temperature": 0}).encode()
    req = urllib.request.Request(url() + "/v1/chat/completions", data=body,
                                 headers={"content-type": "application/json", "x-visitor-id": visitor})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=timeout or float(os.environ.get("LLM_TIMEOUT", "60"))) as r:  # noqa: S310
                d = json.loads(r.read())
            tier = d.get("x_tier", "?")
            if tier == "offline":
                raise GatewayError("the gateway has no language model available right now (offline tier)")
            return {"text": d["choices"][0]["message"]["content"], "tier": tier,
                    "label": d.get("x_label", tier)}
        except urllib.error.HTTPError as e:
            if e.code != 429:
                raise GatewayError(f"gateway HTTP {e.code}") from e
            if not _retryable(e):
                raise GatewayError("free model allowance used up for now") from e
            if attempt == 2:
                raise GatewayError("the free model is busy; ask again in a few seconds") from e
            time.sleep(8)
        except (urllib.error.URLError, TimeoutError, KeyError, ValueError) as e:
            raise GatewayError(f"gateway unavailable ({type(e).__name__})") from e
    raise AssertionError("unreachable")


def _retryable(e: urllib.error.HTTPError) -> bool:
    try:
        return bool(json.loads(e.read())["error"]["retryable"])
    except (ValueError, KeyError, TypeError):
        return False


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
