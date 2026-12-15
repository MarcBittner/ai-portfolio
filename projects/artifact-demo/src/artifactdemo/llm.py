from __future__ import annotations

import json
import os
import urllib.request


def chat(system: str, prompt: str, visitor: str, max_tokens: int) -> dict:
    """Returns {text, tier, label, error}. Never raises; the caller uses the rules engine when there is no answer."""
    url = os.environ.get("LLM_GATEWAY_URL", "")
    out = {"text": "", "tier": None, "label": None, "error": None}
    if not url:
        out["error"] = "no model gateway configured"
        return out
    try:
        req = urllib.request.Request(
            url.rstrip("/") + "/v1/chat/completions", method="POST",
            data=json.dumps({"messages": [{"role": "system", "content": system},
                                          {"role": "user", "content": prompt}],
                             "max_tokens": max_tokens, "temperature": 0,
                             **({"model": m} if (m := os.environ.get("LLM_MODEL")) else {})}).encode(),
            headers={"content-type": "application/json", "x-visitor-id": visitor[:80]})
        with urllib.request.urlopen(req, timeout=90) as r:
            d = json.loads(r.read())
        out["tier"] = d.get("x_tier")
        out["label"] = d.get("x_label") or d.get("model")
        if out["tier"] == "offline":
            out["error"] = "gateway answered from its offline tier"
        else:
            out["text"] = d["choices"][0]["message"]["content"] or ""
    except (OSError, ValueError, KeyError) as e:
        out["error"] = f"model unavailable ({type(e).__name__})"
    return out
