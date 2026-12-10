import json
import os
import time
import urllib.error
import urllib.request

URL = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
TIMEOUT = float(os.environ.get("LLM_TIMEOUT", "170"))


def _error(e: urllib.error.HTTPError) -> dict:
    if not hasattr(e, "body_error"):
        try:
            d = json.loads(e.read())
            e.body_error = d.get("error", {}) | {"retryable": d.get("retryable") or d.get("error", {}).get("retryable")}
        except (ValueError, AttributeError, TypeError):
            e.body_error = {}
    return e.body_error


def _retryable(e: urllib.error.HTTPError) -> bool:
    return bool(_error(e).get("retryable"))


def chat(system: str, prompt: str, visitor: str = "", max_tokens: int = 90) -> dict:
    """One call through the shared gateway; returns text plus the tier that answered."""
    if not URL:
        raise RuntimeError("LLM_GATEWAY_URL is not set")
    req = urllib.request.Request(
        URL + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system},
                                      {"role": "user", "content": prompt}],
                         "max_tokens": max_tokens, "temperature": 0}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor}, method="POST")
    t0 = time.perf_counter()
    try:
        for attempt in range(4):
            try:
                with urllib.request.urlopen(req, timeout=TIMEOUT) as r:  # noqa: S310 - operator-set URL
                    d = json.loads(r.read())
                break
            except urllib.error.HTTPError as e:
                # a full model queue is 429 with retryable=true; visitor limits are not retryable
                if e.code != 429 or attempt == 3 or not _retryable(e):
                    raise
                time.sleep(10)
    except urllib.error.HTTPError as e:
        detail = ""
        if e.code == 429:
            detail = f" ({_error(e).get('limit', 'busy')})"
        raise RuntimeError(f"gateway rate limit or queue full{detail}, try later" if e.code == 429
                           else f"gateway HTTP {e.code}") from e
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise RuntimeError(f"gateway unreachable ({type(e).__name__})") from e
    return {"text": d["choices"][0]["message"]["content"], "tier": d.get("x_tier", "unknown"),
            "label": d.get("x_label", ""), "model": d.get("model", ""),
            "ms": round((time.perf_counter() - t0) * 1000)}
