"""Shared LLM gateway client. The model only phrases text; findings, severities and
verdicts come from code. Any failure falls back to a deterministic template and the
label says so."""
from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request


def gateway_url() -> str:
    return os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")


def _send(req: urllib.request.Request, tries: int = 3) -> dict:
    for n in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:  # noqa: S310 - operator-set URL
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            # A full model queue is marked retryable; a spent visitor allowance is not.
            if e.code != 429 or n == tries - 1 or b'"retryable": true' not in e.read().replace(b'":true', b'": true'):
                raise
            time.sleep(8)
    raise AssertionError("unreachable")


def chat(system: str, prompt: str, fallback: str, visitor: str = "", max_tokens: int = 220) -> dict:
    base = gateway_url()
    if not base:
        return {"text": fallback, "tier": "offline", "label": "deterministic template (no gateway configured)"}
    req = urllib.request.Request(
        base + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system},
                                      {"role": "user", "content": prompt}],
                         "max_tokens": max_tokens}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
    )
    try:
        d = _send(req)
        text = d["choices"][0]["message"]["content"].strip()
        tier, label = d.get("x_tier", "?"), d.get("x_label", "")
    except urllib.error.HTTPError as e:
        why = "model busy or visitor rate limit reached" if e.code == 429 else f"gateway HTTP {e.code}"
        return {"text": fallback, "tier": "offline", "label": f"deterministic template ({why})"}
    except (OSError, KeyError, ValueError, IndexError):
        return {"text": fallback, "tier": "offline", "label": "deterministic template (gateway unreachable)"}
    if tier == "offline":
        # The gateway's offline tier echoes the prompt; never show that as an answer.
        return {"text": fallback, "tier": "offline", "label": "deterministic template (no model reachable)"}
    text = re.sub(r"^#+\s*.*\n+", "", text).replace("**", "").strip()
    if text and text[-1] not in ".!?" and max(text.rfind(". "), text.rfind("? ")) > 0:
        text = text[: max(text.rfind(". "), text.rfind("? ")) + 1]
    if not text or len(text) > 1200:
        return {"text": fallback, "tier": "offline", "label": "deterministic template (model reply rejected)"}
    if tier == "fallback":
        label = label or "answered by a small fallback model"
    return {"text": text, "tier": tier, "label": label}
