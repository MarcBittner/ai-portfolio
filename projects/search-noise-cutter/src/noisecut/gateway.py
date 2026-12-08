"""Shared LLM gateway client (stdlib only). Never raises."""

import json
import os
import urllib.error
import urllib.request

DEFAULT_URL = "https://llm-gateway.demo.tanglement.ai"


def gateway_url() -> str:
    return os.environ.get("LLM_GATEWAY_URL", DEFAULT_URL).rstrip("/")


def chat(system: str, prompt: str, max_tokens: int, visitor: str = "",
         timeout: float = 60.0) -> dict | None:
    try:
        req = urllib.request.Request(
            gateway_url() + "/v1/chat/completions",
            data=json.dumps({"messages": [{"role": "system", "content": system},
                                          {"role": "user", "content": prompt}],
                             "max_tokens": max_tokens}).encode(),
            headers={"content-type": "application/json", "x-visitor-id": visitor},
        )
        with urllib.request.urlopen(req, timeout=timeout) as r:
            d = json.loads(r.read())
        return {"text": d["choices"][0]["message"]["content"],
                "tier": d.get("x_tier", "unknown"), "label": d.get("x_label", "")}
    except urllib.error.HTTPError as e:
        if e.code == 429:
            return {"text": "", "tier": "rate-limited",
                    "label": "Gateway visitor limit reached; try again later."}
        return None
    except Exception:  # noqa: BLE001
        return None


def parse_json(text: str) -> dict | None:
    try:
        obj = json.loads(text[text.index("{"): text.rindex("}") + 1])
        return obj if isinstance(obj, dict) else None
    except (ValueError, TypeError):
        return None
