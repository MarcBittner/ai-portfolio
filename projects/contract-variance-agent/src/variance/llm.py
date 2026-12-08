import json
import os
import urllib.error
import urllib.request


def chat(system: str, prompt: str, max_tokens: int = 60, visitor: str = "") -> dict:
    """Returns {ok, text, tier, label}. ok is False when no model answered; callers then use code and say so."""
    base = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not base:
        return {"ok": False, "text": "", "tier": "none", "label": "no model configured"}
    body = {
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
        "max_tokens": max_tokens,
        "temperature": 0,
    }
    req = urllib.request.Request(
        base + "/v1/chat/completions",
        data=json.dumps(body).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor, "user-agent": "contract-variance-agent"},
    )
    try:
        with urllib.request.urlopen(req, timeout=float(os.environ.get("LLM_TIMEOUT", "60"))) as r:
            d = json.loads(r.read())
        tier = d.get("x_tier", "model")
        return {
            "ok": tier != "offline",
            "text": d["choices"][0]["message"]["content"].strip(),
            "tier": tier,
            "label": d.get("x_label") or tier,
        }
    except urllib.error.HTTPError as e:
        why = "model busy or visitor limit reached" if e.code == 429 else f"gateway error {e.code}"
    except (OSError, ValueError, KeyError):
        why = "model unreachable"
    return {"ok": False, "text": "", "tier": "none", "label": why}
