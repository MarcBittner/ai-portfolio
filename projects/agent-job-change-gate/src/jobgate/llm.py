"""Client for the shared free LLM gateway (stdlib only)."""

import json
import os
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


def chat(system: str, prompt: str, max_tokens: int = 60, visitor: str = "") -> Reply:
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
    timeout = float(os.environ.get("LLM_TIMEOUT", "20"))
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310 - operator URL
            d = json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        raise Unavailable("it is busy" if e.code == 429 else f"HTTP {e.code}") from e
    except (urllib.error.URLError, OSError, ValueError) as e:
        slow = isinstance(e, TimeoutError)
        raise Unavailable("no reply in time" if slow else type(e).__name__) from e
    tier = d.get("x_tier", "unknown")
    if tier == "offline":
        raise Unavailable("gateway is on its offline tier")
    try:
        text = d["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as e:
        raise Unavailable("malformed gateway reply") from e
    return Reply(text, tier, d.get("model", ""), d.get("x_label", ""))
