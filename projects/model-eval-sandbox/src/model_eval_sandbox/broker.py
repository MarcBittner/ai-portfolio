"""Inference broker: the only path from a sandboxed model to anything outside it.

Calls go to the shared LLM gateway and nowhere else. The answer carries the tier that
produced it so the UI can say when a small fallback model or offline text answered.
"""
import json
import os
import urllib.error
import urllib.request

DEFAULT_GATEWAY = "https://llm-gateway.demo.tanglement.ai"
MAX_PROMPT = 4000


def gateway_url() -> str:
    return os.environ.get("LLM_GATEWAY_URL", DEFAULT_GATEWAY).rstrip("/")


def chat(system: str, prompt: str, visitor: str = "", max_tokens: int = 300, timeout: float = 60) -> dict:
    url = gateway_url()
    if not url:
        return {"text": "", "tier": "unreachable", "label": "no gateway configured"}
    req = urllib.request.Request(
        url + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system},
                                      {"role": "user", "content": prompt[:MAX_PROMPT]}],
                         "max_tokens": max_tokens}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310 - fixed gateway host
            d = json.loads(r.read())
        return {"text": d["choices"][0]["message"]["content"], "tier": d.get("x_tier", "unknown"),
                "label": d.get("x_label", "")}
    except urllib.error.HTTPError as e:
        return {"text": "", "tier": "rate-limited" if e.code == 429 else "unreachable",
                "label": f"gateway answered HTTP {e.code}"}
    except Exception as e:  # noqa: BLE001
        return {"text": "", "tier": "unreachable", "label": type(e).__name__}
