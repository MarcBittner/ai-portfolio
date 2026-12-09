"""Shared-gateway client. The model words the operations note; code checks every number it uses."""

import json
import os
import re
import urllib.error
import urllib.request

GATEWAY = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
TIMEOUT = float(os.environ.get("LLM_TIMEOUT", "90"))
MODEL = os.environ.get("LLM_MODEL", "")
NUMBER = re.compile(r"(?<![\w.])\d+(?:\.\d+)?")


class GatewayUnavailable(Exception):
    pass


def chat(system: str, prompt: str, visitor: str = "", max_tokens: int = 220) -> tuple[str, str, str]:
    if not GATEWAY:
        raise GatewayUnavailable("no gateway configured")
    body = {"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
            "max_tokens": max_tokens, "temperature": 0}
    if MODEL:
        body["model"] = MODEL
    req = urllib.request.Request(
        GATEWAY + "/v1/chat/completions", data=json.dumps(body).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:  # noqa: S310 - operator-set URL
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


def check_note(text: str, facts: str) -> list[str]:
    allowed = {float(n) for n in NUMBER.findall(facts)}
    problems = [f"number {n} is not in the reconciliation" for n in NUMBER.findall(text)
                if float(n) not in allowed]
    known = set(re.findall(r"\bPAY-\d+\b", facts))
    problems += [f"unknown payment {i}" for i in re.findall(r"\bPAY-\d+\b", text) if i not in known]
    if re.search(r"\b(all|everything|every payment)\s+(payments?\s+)?(reconciles?|matche?s?|matched)", text, re.I) and "no breaks" not in facts:
        problems.append("says everything reconciles, but there are breaks")
    return problems


def note(facts: str, visitor: str = "") -> dict:
    prompt = ("Rewrite this payment reconciliation result as a short note from the payments engineering "
              "manager to the operations lead, four sentences at most. Keep every number and payment id "
              f"exactly and add none.\nFacts: {facts}")
    text, tier, label = chat("You write plain operations notes. No greeting.", prompt, visitor)
    return {"text": text.strip(), "problems": check_note(text, facts), "tier": tier, "label": label}
