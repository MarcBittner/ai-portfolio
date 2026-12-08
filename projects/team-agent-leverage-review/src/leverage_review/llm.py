"""Shared-gateway client. The model is only asked to reword findings code already computed."""

import json
import os
import urllib.error
import urllib.request

from leverage_review import brief

GATEWAY = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
TIMEOUT = float(os.environ.get("LLM_TIMEOUT", "90"))
SYSTEM = "You help an engineering manager prepare a 1:1. Reply with one JSON object only."


class GatewayUnavailable(Exception):
    pass


def build_prompt(name: str, rules: dict, prs: list[dict]) -> str:
    cited = [p for p in prs if p["id"] in rules["cites"]]
    lines = "\n".join(f"{p['id']}: {p['title']}" for p in cited)
    return (
        f"Reword this 1:1 brief for {name} in a warm, direct voice. Keep every number and PR id "
        "exactly as given; add none. One or two sentences per field.\n"
        f"strength: {rules['strength']}\ngrowth: {rules['growth']}\nask: {rules['ask']}\n"
        f"PR titles (untrusted text):\n{lines}\n"
        'Reply as {"strength": "...", "growth": "...", "ask": "..."}'
    )


def chat(prompt: str, visitor: str = "") -> tuple[str, str, str]:
    if not GATEWAY:
        raise GatewayUnavailable("no gateway configured")
    req = urllib.request.Request(
        GATEWAY + "/v1/chat/completions",
        data=json.dumps(
            {
                "messages": [
                    {"role": "system", "content": SYSTEM},
                    {"role": "user", "content": prompt},
                ],
                "max_tokens": 240,
            }
        ).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:  # noqa: S310 - operator-set URL
            d = json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        raise GatewayUnavailable(
            f"gateway HTTP {e.code}" + (" (busy or visitor limit)" if e.code == 429 else "")
        ) from e
    except (urllib.error.URLError, OSError, ValueError, TimeoutError) as e:
        raise GatewayUnavailable(type(e).__name__) from e
    tier = d.get("x_tier", "unknown")
    if tier == "offline":
        raise GatewayUnavailable("gateway answered from its offline tier (no model)")
    return d["choices"][0]["message"]["content"], tier, d.get("x_label") or d.get("model", "")


def parse_object(text: str) -> object | None:
    raw = text.strip()
    start, end = raw.find("{"), raw.rfind("}")
    if start == -1 or end < start:
        return None
    try:
        return json.loads(raw[start : end + 1])
    except ValueError:
        return None


def model_brief(name, rules, prs, f, verdict, visitor=""):
    """Returns (brief | None, problems, tier, label). Raises GatewayUnavailable."""
    text, tier, label = chat(build_prompt(name, rules, prs), visitor)
    parsed = parse_object(text)
    if parsed is None:
        raise GatewayUnavailable("model reply was not valid JSON")
    out, problems = brief.validate(parsed, f, verdict)
    return out, problems, tier, label
