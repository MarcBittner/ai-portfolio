"""Gateway client and the PII scrub applied before any transcript text leaves the process."""

import json
import os
import re
import urllib.error
import urllib.request

from coachtel.skills import SKILLS, validate

GATEWAY = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
TIMEOUT = float(os.environ.get("LLM_TIMEOUT", "75"))
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")
PHONE = re.compile(r"\+?\d[\d\s().-]{7,}\d")

SYSTEM = "You rate how a person uses an AI assistant. Reply with JSON only."


def scrub(text: str, names: list[str]) -> str:
    text = EMAIL.sub("[EMAIL]", text)
    text = PHONE.sub("[PHONE]", text)
    for full in sorted(names, key=len, reverse=True):
        for part in (full, *full.split()):
            text = re.sub(rf"\b{re.escape(part)}(?:'s)?\b", "[NAME]", text)
    return text


def build_prompt(turns: list[str]) -> str:
    skills = "\n".join(f"- {k}: {v}" for k, v in SKILLS.items())
    body = "\n".join(f"{i + 1}. {t[:160]}" for i, t in enumerate(turns[:8]))
    return (
        f"Skills:\n{skills}\n\nThe person's messages:\n{body}\n\n"
        'Return a JSON list of at most 4 items {"skill": <skill>, "level": 1-3, "quote": <text '
        "copied word for word from one message>}. Only include skills clearly shown."
    )


class GatewayUnavailable(Exception):
    pass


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
                "max_tokens": 220,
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


def parse_json(text: str) -> object | None:
    raw = text.strip()
    if raw.count("```") >= 2:
        raw = raw.split("```")[1].removeprefix("json").strip()
    start, end = raw.find("["), raw.rfind("]")
    if start == -1 or end < start:
        return None
    try:
        return json.loads(raw[start : end + 1])
    except ValueError:
        return None


def model_extract(turns: list[str], visitor: str = ""):
    """Returns (signals, rejected, tier, label). Raises GatewayUnavailable."""
    text, tier, label = chat(build_prompt(turns), visitor)
    parsed = parse_json(text)
    if parsed is None:
        raise GatewayUnavailable("model reply was not valid JSON")
    signals, rejected = validate(parsed, turns)
    return signals, rejected, tier, label
