"""Client for the shared free LLM gateway (stdlib only)."""

import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass


class Unavailable(Exception):
    pass


@dataclass
class Reply:
    text: str
    tier: str
    model: str
    label: str

    @property
    def source(self) -> str:
        who = f"{self.tier}: {self.model}"
        return f"{who} ({self.label})" if self.tier == "fallback" and self.label else who


def gateway_url() -> str:
    return os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")


def _busy_retry_after(e: urllib.error.HTTPError) -> float | None:
    """The gateway answers 429 with retryable=true when its CPU model queue is full (not for a visitor limit)."""
    if e.code != 429:
        return None
    try:
        err = json.loads(e.read().decode()).get("error", {})
    except (ValueError, OSError):
        return None
    return min(float(err.get("retry_after", 10)), 15.0) if err.get("retryable") else None


def chat(system: str, prompt: str, max_tokens: int = 12, visitor: str = "") -> Reply:
    url = gateway_url()
    if not url:
        raise Unavailable("no gateway configured")
    req = urllib.request.Request(
        url + "/v1/chat/completions",
        data=json.dumps(
            {
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": prompt},
                ],
                "max_tokens": max_tokens,
                "temperature": 0,
            }
        ).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
        method="POST",
    )
    timeout = float(os.environ.get("LLM_TIMEOUT", "30"))
    attempts = int(os.environ.get("LLM_BUSY_RETRIES", "3"))
    for attempt in range(attempts + 1):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310 - operator URL
                d = json.loads(r.read().decode())
            break
        except urllib.error.HTTPError as e:
            retry_after = _busy_retry_after(e)
            if retry_after is not None and attempt < attempts:
                time.sleep(retry_after)
                continue
            raise Unavailable("model busy" if retry_after is not None else "rate limited" if e.code == 429 else f"HTTP {e.code}") from e
        except (urllib.error.URLError, OSError, ValueError) as e:
            raise Unavailable(type(e).__name__) from e
    tier = d.get("x_tier", "unknown")
    if tier == "offline":
        raise Unavailable("gateway is on its offline tier")
    try:
        text = d["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as e:
        raise Unavailable("malformed gateway reply") from e
    return Reply(text, tier, d.get("model", ""), d.get("x_label", ""))
