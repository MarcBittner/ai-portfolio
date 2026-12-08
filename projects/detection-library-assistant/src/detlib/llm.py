import json
import os
import time
import urllib.error
import urllib.request


def chat(system: str, prompt: str, max_tokens: int = 150) -> dict:
    """Returns {text, tier, label} or {error}. Never raises."""
    base = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not base:
        return {"error": "no gateway configured"}
    req = urllib.request.Request(
        base + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": max_tokens, "temperature": 0}).encode(),
        headers={"content-type": "application/json"},
    )
    try:
        for attempt in (0, 1):
            try:
                with urllib.request.urlopen(req, timeout=int(os.environ.get("LLM_TIMEOUT", "75"))) as r:
                    d = json.loads(r.read())
                break
            except urllib.error.HTTPError as e:
                if e.code != 429 or attempt:
                    raise
                time.sleep(min(int(e.headers.get("Retry-After", "10")), 15))
        return {"text": d["choices"][0]["message"]["content"], "tier": d.get("x_tier", "?"), "label": d.get("x_label", "")}
    except urllib.error.HTTPError as e:
        return {"error": "gateway limit reached, try later" if e.code == 429 else f"gateway HTTP {e.code}"}
    except Exception as e:  # noqa: BLE001
        return {"error": f"gateway unreachable ({type(e).__name__})"}


def parse_json(text: str) -> dict | None:
    a, b = text.find("{"), text.rfind("}")
    if a < 0 or b <= a:
        return None
    try:
        v = json.loads(text[a:b + 1])
    except ValueError:
        return None
    return v if isinstance(v, dict) else None
