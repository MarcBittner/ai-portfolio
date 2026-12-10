"""One call to the shared LLM gateway. Never raises: callers get a labelled tier either way."""

import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass


@dataclass
class LLMResult:
    text: str
    tier: str
    label: str
    model: str
    ms: int

    @property
    def answered(self) -> bool:
        return self.tier in ("free", "fallback", "cache")

    def to_dict(self) -> dict:
        return {"tier": self.tier, "label": self.label, "model": self.model, "ms": self.ms, "answered": self.answered}


def gateway_url() -> str:
    return os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")


def complete(
    system: str, prompt: str, max_tokens: int = 60, visitor: str = "", timeout: float | None = None
) -> LLMResult:
    url = gateway_url()
    t0 = time.monotonic()

    def done(text: str, tier: str, label: str, model: str = "") -> LLMResult:
        return LLMResult(text, tier, label, model, int((time.monotonic() - t0) * 1000))

    if not url:
        return done("", "offline", "no model configured: deterministic template used")
    req = urllib.request.Request(
        url + "/v1/chat/completions",
        data=json.dumps(
            {
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                "max_tokens": max_tokens,
                "temperature": 0,
            }
        ).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout or float(os.environ.get("LLM_TIMEOUT", "40"))) as r:  # noqa: S310
            data = json.loads(r.read().decode())
        tier = data.get("x_tier", "unknown")
        label = data.get("x_label") or {"free": "free hosted model", "cache": "cached model answer"}.get(tier, tier)
        text = data["choices"][0]["message"]["content"]
    except urllib.error.HTTPError as e:
        if e.code == 429:
            return done("", "rate_limited", "model allowance used up for now: deterministic template used")
        return done("", "unreachable", f"model gateway error {e.code}: deterministic template used")
    except (urllib.error.URLError, OSError, KeyError, ValueError, TimeoutError) as e:
        return done("", "unreachable", f"model gateway unreachable ({type(e).__name__}): deterministic template used")
    if tier == "offline":
        return done("", "offline", "gateway's offline tier answered: deterministic template used")
    return done(text, tier, label, data.get("model", ""))
