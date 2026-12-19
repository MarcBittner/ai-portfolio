"""One OpenAI-compatible call through the shared gateway. Absent or failing, the caller says so and uses its rules."""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request


class ModelUnavailable(Exception):
    pass


def configured() -> bool:
    return bool(os.environ.get("LLM_GATEWAY_URL"))


def chat(system: str, prompt: str, visitor: str = "", max_tokens: int = 400, timeout: float | None = None) -> tuple[str, dict]:
    base = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not base:
        raise ModelUnavailable("no model gateway is configured on this server")
    body = json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}], "max_tokens": max_tokens}).encode()
    req = urllib.request.Request(base + "/v1/chat/completions", data=body, headers={"content-type": "application/json", "x-visitor-id": visitor})
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout or float(os.environ.get("LLM_TIMEOUT", "40"))) as r:
            d = json.loads(r.read())
    except urllib.error.HTTPError as e:
        raise ModelUnavailable(f"gateway answered HTTP {e.code}") from e
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as e:
        raise ModelUnavailable(f"gateway unreachable: {e}") from e
    text = d["choices"][0]["message"]["content"]
    meta = {"ms": round((time.perf_counter() - t0) * 1000), "tier": d.get("x_tier", ""), "label": d.get("x_label", ""), "tokens_in": len(prompt) // 4, "tokens_out": len(text) // 4}
    return text, meta
