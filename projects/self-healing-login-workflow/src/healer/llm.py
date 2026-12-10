"""Client for the shared LLM gateway. Returns None when no gateway is configured."""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request


def gateway_chat(system: str, prompt: str, visitor: str = "", max_tokens: int = 110,
                 timeout: float = 20.0) -> dict | None:
    url = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not url:
        return None
    req = urllib.request.Request(
        url + "/v1/chat/completions", method="POST",
        data=json.dumps({"messages": [{"role": "system", "content": system},
                                      {"role": "user", "content": prompt}],
                         "max_tokens": max_tokens}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor[:80]})
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            d = json.loads(r.read())
    except urllib.error.HTTPError as e:
        return {"error": f"gateway HTTP {e.code}", "ms": round((time.perf_counter() - t0) * 1000)}
    except (urllib.error.URLError, OSError, ValueError) as e:
        return {"error": f"gateway unreachable ({type(e).__name__})",
                "ms": round((time.perf_counter() - t0) * 1000)}
    return {"text": (d["choices"][0]["message"]["content"] or "").strip(),
            "tier": d.get("x_tier"), "label": d.get("x_label") or d.get("model"),
            "ms": round((time.perf_counter() - t0) * 1000)}
