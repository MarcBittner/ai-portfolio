"""One call to the shared llm-gateway; the answer always carries its tier label."""

import json
import os
import time
import urllib.error
import urllib.request

GATEWAY = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
TIMEOUT = float(os.environ.get("LLM_TIMEOUT", "60"))
BUSY_RETRIES = 4
last_error = ""


def chat(system: str, prompt: str, visitor: str = "", max_tokens: int = 160) -> dict | None:
    """Return {text, tier, label}, or None with ``last_error`` set when the gateway is
    unset, unreachable or rate-limited. A busy fallback model (429, retryable) is retried."""
    global last_error
    if not GATEWAY:
        last_error = "no gateway configured"
        return None
    body = json.dumps({"messages": [{"role": "system", "content": system},
                                    {"role": "user", "content": prompt}],
                       "max_tokens": max_tokens, "temperature": 0}).encode()
    deadline = time.monotonic() + TIMEOUT
    for attempt in range(BUSY_RETRIES):
        req = urllib.request.Request(
            GATEWAY + "/v1/chat/completions", data=body,
            headers={"content-type": "application/json", "x-visitor-id": visitor})
        try:
            with urllib.request.urlopen(req, timeout=max(5.0, deadline - time.monotonic())) as r:  # noqa: S310 - configured URL
                d = json.loads(r.read())
            return {"text": d["choices"][0]["message"]["content"],
                    "tier": d.get("x_tier", "unknown"), "label": d.get("x_label", "")}
        except urllib.error.HTTPError as exc:
            info = _error_body(exc)
            last_error = f"gateway HTTP {exc.code} ({info.get('limit', 'error')})"
            if exc.code == 429 and info.get("retryable") and attempt < BUSY_RETRIES - 1 \
                    and time.monotonic() < deadline - 15:
                time.sleep(min(float(info.get("retry_after", 8)), 15))
                continue
            return None
        except (urllib.error.URLError, OSError, ValueError, KeyError) as exc:
            last_error = f"gateway unreachable ({type(exc).__name__})"
            return None
    return None


def _error_body(exc: urllib.error.HTTPError) -> dict:
    try:
        return json.loads(exc.read()).get("error", {})
    except (ValueError, AttributeError):
        return {}
