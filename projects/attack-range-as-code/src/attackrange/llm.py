import json
import os
import urllib.error
import urllib.request


def chat(system: str, prompt: str, max_tokens: int = 120, visitor: str = "") -> dict:
    """Returns {text, tier, label} or {error}. Never raises."""
    base = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not base:
        return {"error": "no gateway configured"}
    messages = [{"role": "system", "content": system}, {"role": "user", "content": prompt}]
    req = urllib.request.Request(
        base + "/v1/chat/completions",
        data=json.dumps({"messages": messages, "max_tokens": max_tokens, "temperature": 0}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
    )
    try:
        with urllib.request.urlopen(req, timeout=int(os.environ.get("LLM_TIMEOUT", "75"))) as r:
            d = json.loads(r.read())
        return {"text": d["choices"][0]["message"]["content"], "tier": d.get("x_tier", "?"), "label": d.get("x_label", "")}
    except urllib.error.HTTPError as e:
        return {"error": "gateway limit reached, try later" if e.code == 429 else f"gateway HTTP {e.code}"}
    except Exception as e:  # noqa: BLE001
        return {"error": f"gateway unreachable ({type(e).__name__})"}
