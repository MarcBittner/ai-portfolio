"""Client for the shared LLM gateway (OpenAI-compatible, tiered). A busy CPU lane answers 429 retryable: wait and retry."""
import contextlib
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
    body = json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                       "max_tokens": max_tokens}).encode()
    tries = int(os.environ.get("LLM_BUSY_RETRIES", "4"))
    for attempt in range(tries + 1):
        req = urllib.request.Request(base + "/v1/chat/completions", data=body,
                                     headers={"content-type": "application/json", "x-visitor-id": visitor})
        try:
            with urllib.request.urlopen(req, timeout=float(os.environ.get("LLM_TIMEOUT", "100"))) as r:  # noqa: S310
                d = json.loads(r.read())
            return d["choices"][0]["message"]["content"], d.get("x_tier", "unknown"), d.get("x_label", "")
        except urllib.error.HTTPError as e:
            info = {}
            with contextlib.suppress(ValueError, AttributeError):
                info = json.loads(e.read()).get("error", {})
            if e.code == 429 and info.get("retryable") and attempt < tries:
                time.sleep(min(float(info.get("retry_after", 10)), 15))
                continue
            if e.code == 429:
                raise GatewayError("the shared model is busy" if info.get("limit") == "busy"
                                   else "visitor allowance used up (shared free gateway, 10 calls per hour)") from e
            raise GatewayError(f"HTTP {e.code}") from e
        except (urllib.error.URLError, OSError, KeyError, ValueError, TimeoutError) as e:
            raise GatewayError(type(e).__name__) from e
    raise GatewayError("the shared model is busy")
