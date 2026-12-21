"""Shared LLM gateway client. Any failure returns the caller's deterministic text and says why."""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request


def gateway_url() -> str:
    return os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")


def chat(system: str, prompt: str, fallback: str = "", visitor: str = "", max_tokens: int = 160,
         timeout: float = 60.0) -> dict:
    base = gateway_url()
    if not base:
        return {"text": fallback, "tier": "offline", "label": "deterministic template (no gateway configured)"}
    req = urllib.request.Request(
        base + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system},
                                      {"role": "user", "content": prompt}],
                         "max_tokens": max_tokens}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor or "pas-engine"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310 - operator-set URL
            d = json.loads(r.read())
        text = d["choices"][0]["message"]["content"].strip()
        tier = d.get("x_tier", "?")
        label = d.get("x_label", "")
    except urllib.error.HTTPError as e:
        why = "rate limit reached" if e.code == 429 else f"gateway HTTP {e.code}"
        return {"text": fallback, "tier": "offline", "label": f"deterministic template ({why})"}
    except TimeoutError:
        return {"text": fallback, "tier": "offline", "label": "deterministic template (gateway timeout)"}
    except urllib.error.URLError as e:
        if isinstance(getattr(e, "reason", None), TimeoutError):
            return {"text": fallback, "tier": "offline", "label": "deterministic template (gateway timeout)"}
        return {"text": fallback, "tier": "offline", "label": "deterministic template (gateway unreachable)"}
    except (OSError, KeyError, ValueError, IndexError):
        return {"text": fallback, "tier": "offline", "label": "deterministic template (gateway unreachable)"}
    if tier in ("fallback", "offline") and not label:
        label = "answered by a smaller model on the shared gateway"
    return {"text": text, "tier": tier or "?", "label": label}
