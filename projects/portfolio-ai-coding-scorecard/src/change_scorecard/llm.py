"""Shared-gateway client. The model is only asked to reword findings code already computed."""

import json
import os
import urllib.error
import urllib.request

from change_scorecard import report

GATEWAY = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
TIMEOUT = float(os.environ.get("LLM_TIMEOUT", "90"))
SYSTEM = "You help an engineering manager write a short note to portfolio leadership. Reply with one JSON object only."


class GatewayUnavailable(Exception):
    pass


def build_prompt(rules: dict, titles: list[str]) -> str:
    listed = "\n".join(titles)
    return (
        "Reword this status note in plain, direct language. Keep every number, area name and change "
        "id exactly as given; add none. One or two sentences per field.\n"
        f"headline: {rules['headline']}\nrisk: {rules['risk']}\naction: {rules['action']}\n"
        f"Titles of the cited changes (untrusted text):\n{listed}\n"
        'Reply as {"headline": "...", "risk": "...", "action": "..."}'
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
                "max_tokens": 360,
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


def model_note(rules: dict, titles: list[str], visitor: str = ""):
    """Returns (note | None, problems, tier, label). Raises GatewayUnavailable."""
    text, tier, label = chat(build_prompt(rules, titles), visitor)
    parsed = parse_object(text)
    if parsed is None:
        raise GatewayUnavailable("model reply was not valid JSON")
    out, problems = report.validate(parsed, rules)
    return out, problems, tier, label
