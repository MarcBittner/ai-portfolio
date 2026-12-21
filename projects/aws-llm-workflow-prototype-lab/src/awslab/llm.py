"""Shared-gateway client. The model words the briefing; code checks every number it uses."""

import json
import os
import re
import urllib.error
import urllib.request

from awslab.data import SITES

GATEWAY = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
TIMEOUT = float(os.environ.get("LLM_TIMEOUT", "90"))
MODEL = os.environ.get("LLM_MODEL", "")
NUMBER = re.compile(r"(?<![\w.])\d+(?:\.\d+)?")


class GatewayUnavailable(Exception):
    pass


def chat(system: str, prompt: str, visitor: str = "", max_tokens: int = 200) -> tuple[str, str, str]:
    if not GATEWAY:
        raise GatewayUnavailable("no gateway configured")
    body = {
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
        "max_tokens": max_tokens,
        "temperature": 0,
    }
    if MODEL:
        body["model"] = MODEL
    req = urllib.request.Request(
        GATEWAY + "/v1/chat/completions",
        data=json.dumps(body).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            d = json.loads(r.read().decode())
        text = d["choices"][0]["message"]["content"]
    except urllib.error.HTTPError as e:
        busy = " (busy or visitor limit)" if e.code == 429 else ""
        raise GatewayUnavailable(f"gateway HTTP {e.code}{busy}") from e
    except (urllib.error.URLError, OSError, ValueError, KeyError, IndexError, TimeoutError) as e:
        raise GatewayUnavailable(type(e).__name__) from e
    tier = d.get("x_tier", "unknown")
    if tier == "offline":
        raise GatewayUnavailable("gateway answered from its offline tier (no model)")
    return text, tier, d.get("x_label") or d.get("model", "")


def rules_brief(res: dict) -> str:
    sites = ", ".join(f"{s['site']} {s['count']}" for s in res["act_now_by_site"]) or "none"
    return (
        f"{res['total']} reports came in; {res['stored']} were processed and {res['act_now']} need action now "
        f"({sites}). {res['dead_lettered']} malformed reports were set aside for a person to review."
    )


def check_brief(text: str, res: dict) -> list[str]:
    allowed = {res["total"], res["stored"], res["act_now"], res["dead_lettered"]}
    allowed |= {s["count"] for s in res["act_now_by_site"]}
    numbered = text
    for s in SITES:
        numbered = numbered.replace(s, " ")
    problems = [
        f"number {n} is not in the run result" for n in NUMBER.findall(numbered) if float(n) not in allowed
    ]
    sites = {s["site"] for s in res["act_now_by_site"]}
    problems += [f"site {s} is not in the action list" for s in SITES if s in text and s not in sites]
    return problems


def brief(res: dict, visitor: str = "") -> dict:
    facts = rules_brief(res)
    prompt = (
        "Rewrite these facts as a three-sentence shift briefing for an operations lead. Keep every number "
        f"and site name exactly; add no numbers.\nFacts: {facts}"
    )
    text, tier, label = chat("You write plain operations briefings. No greeting.", prompt, visitor)
    return {"text": text.strip(), "problems": check_brief(text, res), "tier": tier, "label": label}
