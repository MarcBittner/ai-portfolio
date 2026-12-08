"""Optional model path through the shared LLM gateway (stdlib only). Never raises."""

import json
import os
import urllib.error
import urllib.request

DEFAULT_URL = "https://llm-gateway-s19b.onrender.com"

SYSTEM = (
    "You answer questions about a case file using ONLY the numbered passages. Reply with JSON "
    'only: {"claims":[{"passage":<number>,"quote":"<text copied exactly from that passage>",'
    '"answer":"<one short sentence>"}]}. If the passages do not contain the answer, reply '
    '{"claims":[]}. Never guess.'
)


def gateway_url() -> str:
    return os.environ.get("LLM_GATEWAY_URL", DEFAULT_URL).rstrip("/")


def chat(system: str, prompt: str, visitor: str = "", timeout: float = 30.0) -> dict | None:
    try:
        req = urllib.request.Request(
            gateway_url() + "/v1/chat/completions",
            data=json.dumps({"messages": [{"role": "system", "content": system},
                                          {"role": "user", "content": prompt}],
                             "max_tokens": 500}).encode(),
            headers={"content-type": "application/json", "x-visitor-id": visitor},
        )
        with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310 - fixed host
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


def parse_claims(text: str) -> list[dict] | None:
    try:
        obj = json.loads(text[text.index("{"): text.rindex("}") + 1])
        claims = obj["claims"]
        return claims if isinstance(claims, list) else None
    except (ValueError, KeyError, TypeError):
        return None
