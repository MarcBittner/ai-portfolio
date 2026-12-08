import json
import os
import time
import urllib.error
import urllib.request

URL = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
TIMEOUT = float(os.environ.get("LLM_TIMEOUT", "100"))
MAX_WAIT = float(os.environ.get("LLM_MAX_WAIT", "75"))


def chat(system: str, prompt: str, visitor: str = "", max_tokens: int = 90) -> dict:
    """One call through the shared gateway; returns text plus the tier that answered.

    A full CPU-lane queue answers 429 with Retry-After: wait and retry until MAX_WAIT is spent.
    """
    if not URL:
        raise RuntimeError("LLM_GATEWAY_URL is not set")
    body = json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                       "max_tokens": max_tokens, "temperature": 0}).encode()
    t0 = time.perf_counter()
    while True:
        req = urllib.request.Request(URL + "/v1/chat/completions", data=body, method="POST",
                                     headers={"content-type": "application/json", "x-visitor-id": visitor})
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as r:  # noqa: S310 - operator-set URL
                d = json.loads(r.read())
            break
        except urllib.error.HTTPError as e:
            if e.code != 429:
                raise RuntimeError(f"gateway HTTP {e.code}") from e
            wait = min(float(e.headers.get("Retry-After", "10") or 10), 15)
            if time.perf_counter() - t0 + wait > MAX_WAIT:
                raise RuntimeError("the shared model is busy, try again in a minute") from e
            time.sleep(wait)
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            raise RuntimeError(f"gateway unreachable ({type(e).__name__})") from e
    return {"text": d["choices"][0]["message"]["content"], "tier": d.get("x_tier", "unknown"),
            "label": d.get("x_label", ""), "model": d.get("model", ""),
            "ms": round((time.perf_counter() - t0) * 1000)}
