"""Client for the shared free LLM gateway (stdlib only). Never raises; offline tier counts as no answer."""

import json
import os
import urllib.request


def chat(system: str, prompt: str, visitor: str = "", max_tokens: int = 450) -> dict:
    base = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not base:
        return {"ok": False, "tier": "none", "label": "no gateway configured", "text": ""}
    req = urllib.request.Request(
        base + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system},
                                      {"role": "user", "content": prompt}],
                         "max_tokens": max_tokens, "temperature": 0}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
    )
    try:
        with urllib.request.urlopen(req, timeout=float(os.environ.get("LLM_TIMEOUT", "45"))) as r:
            d = json.loads(r.read())
        tier = d.get("x_tier", "unknown")
        return {"ok": tier not in ("offline", "none"), "tier": tier, "label": d.get("x_label", tier),
                "text": d["choices"][0]["message"]["content"]}
    except urllib.error.HTTPError as e:
        limited = e.code == 429
        return {"ok": False, "tier": "limited" if limited else "error",
                "label": "visitor allowance used, try again later" if limited else f"gateway HTTP {e.code}",
                "text": ""}
    except Exception as e:  # noqa: BLE001 - a demo call must never raise
        return {"ok": False, "tier": "error", "label": f"gateway unreachable ({type(e).__name__})", "text": ""}
