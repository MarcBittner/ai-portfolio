import json
import os
import time
import urllib.error
import urllib.request

URL = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
TIMEOUT = float(os.environ.get("LLM_TIMEOUT", "170"))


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
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:  # noqa: S310 - operator-set URL
            d = json.loads(r.read())
    except urllib.error.HTTPError as e:
        detail = ""
        if e.code == 429:
            try:
                detail = " (" + json.loads(e.read()).get("error", {}).get("limit", "busy") + ")"
            except (ValueError, AttributeError):
                detail = ""
        raise RuntimeError(f"gateway rate limit or queue full{detail}, try later" if e.code == 429
                           else f"gateway HTTP {e.code}") from e
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise RuntimeError(f"gateway unreachable ({type(e).__name__})") from e
    return {"text": d["choices"][0]["message"]["content"], "tier": d.get("x_tier", "unknown"),
            "label": d.get("x_label", ""), "model": d.get("model", ""),
            "ms": round((time.perf_counter() - t0) * 1000)}
