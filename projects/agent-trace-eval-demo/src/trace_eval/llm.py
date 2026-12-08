"""Optional model explanation through the shared LLM gateway. Scores never depend on it."""

import json
import os
import urllib.error
import urllib.request

SYSTEM = "You review AI agent traces. In one short sentence say the likely cause and the fix."


def gateway_url() -> str:
    return os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")


def explain(summary: str, visitor: str = "") -> dict:
    url = gateway_url()
    if not url:
        return {"tier": "offline", "label": "No gateway configured; no model answered.", "text": ""}
    req = urllib.request.Request(
        url + "/v1/chat/completions",
        data=json.dumps(
            {
                "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": summary}],
                "max_tokens": 50,
            }
        ).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
    )
    try:
        with urllib.request.urlopen(req, timeout=45) as r:  # noqa: S310
            d = json.loads(r.read())
    except urllib.error.HTTPError as e:
        if e.code == 429:
            return {
                "tier": "rate_limited",
                "label": "Gateway allowance used up; try again later.",
                "text": "",
            }
        return {"tier": "error", "label": f"Gateway returned HTTP {e.code}.", "text": ""}
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
        return {"tier": "error", "label": "Gateway unreachable.", "text": ""}
    return {
        "tier": d.get("x_tier", "unknown"),
        "label": d.get("x_label", ""),
        "text": d["choices"][0]["message"]["content"].strip(),
    }
