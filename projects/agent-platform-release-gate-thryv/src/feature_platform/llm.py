"""Live path through the shared gateway; every answer carries the tier that produced it."""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request


def gateway_url() -> str:
    return os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")


def label_comment(prompt: str, comment: str, visitor: str = "") -> dict:
    base = gateway_url()
    if not base:
        return {"text": "", "label": "no gateway configured"}
    req = urllib.request.Request(
        base + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": prompt},
                                      {"role": "user", "content": "Comment: " + comment}],
                         "max_tokens": 8, "temperature": 0}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
    )
    try:
        with urllib.request.urlopen(req, timeout=float(os.environ.get("LLM_TIMEOUT", "90"))) as r:  # noqa: S310
            d = json.loads(r.read())
        usage = d.get("usage") or {}
        return {"text": d["choices"][0]["message"]["content"].strip(), "tier": d.get("x_tier", "unknown"),
                "label": d.get("x_label") or d.get("x_tier", "unknown"),
                "prompt_tokens": usage.get("prompt_tokens"), "completion_tokens": usage.get("completion_tokens")}
    except urllib.error.HTTPError as e:
        return {"text": "", "label": "visitor limit reached" if e.code == 429 else f"gateway error {e.code}"}
    except (urllib.error.URLError, TimeoutError, KeyError, ValueError, OSError):
        return {"text": "", "label": "gateway unreachable"}
