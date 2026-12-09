"""Client for the shared free LLM gateway (OpenAI-compatible, tiered, rate-limited)."""
import json
import os
import time
import urllib.error
import urllib.request


class GatewayError(Exception):
    pass


def configured() -> bool:
    return bool(os.environ.get("LLM_GATEWAY_URL"))


def chat(system: str, prompt: str, visitor: str = "", max_tokens: int = 300) -> tuple[str, str, str]:
    base = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not base:
        raise GatewayError("LLM_GATEWAY_URL not set")
    req = urllib.request.Request(
        base + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system},
                                      {"role": "user", "content": prompt}],
                         "max_tokens": max_tokens}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
    )
    deadline = time.monotonic() + float(os.environ.get("LLM_BUSY_WAIT", "40"))
    while True:
        try:
            with urllib.request.urlopen(req, timeout=float(os.environ.get("LLM_TIMEOUT", "100"))) as r:  # noqa: S310
                d = json.loads(r.read())
            return d["choices"][0]["message"]["content"], d.get("x_tier", "unknown"), d.get("x_label", "")
        except urllib.error.HTTPError as e:
            if e.code != 429:
                raise GatewayError(f"HTTP {e.code}") from e
            if _limit(e) != "busy":
                raise GatewayError("visitor allowance on the shared free model is used up; try later") from e
            if time.monotonic() >= deadline:
                raise GatewayError("the shared free model is busy; try again shortly") from e
            time.sleep(8)
        except (urllib.error.URLError, OSError, KeyError, ValueError, TimeoutError) as e:
            raise GatewayError(type(e).__name__) from e


def _limit(e: urllib.error.HTTPError) -> str:
    try:
        return json.loads(e.read())["error"]["limit"]
    except (OSError, ValueError, KeyError, TypeError):
        return ""
