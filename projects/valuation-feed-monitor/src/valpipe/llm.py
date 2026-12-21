"""Shared-gateway client. The model words the review note; code checks every number it uses."""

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


def check_note(text: str, facts: str, verdict: str) -> list[str]:
    allowed = {float(n) for n in NUMBER.findall(facts)}
    problems = [f"number {n} is not in the computed comparison" for n in NUMBER.findall(text)
                if float(n) not in allowed]
    word = verdict.replace("_", " ")
    stop = verdict in ("HOLD", "BLOCK")
    others = [v for v in ("PUBLISH", "PROMOTE", "HOLD", "BLOCK") if v != word.split()[0]]
    said = [v for v in others if re.search(rf"\b{v}\b", text, re.I)]
    if said and not re.search(rf"\b{word.split()[0]}\b", text, re.I):
        problems.append(f"says {said[0].lower()}, but the verdict was {word.lower()}")
    if stop and re.search(r"\b(safe to|ok to) (ship|publish|promote|deploy)\b", text, re.I):
        problems.append("calls a stopped change safe to ship")
    return problems


def note(facts: str, verdict: str, visitor: str = "") -> dict:
    prompt = ("Rewrite this production-model run review as a short note for the ML team, three "
              "sentences at most. Keep every number exactly, add no numbers, and keep the verdict "
              f"word {verdict}.\nFacts: {facts}")
    text, tier, label = chat("You write plain engineering notes. No greeting.", prompt, visitor)
    return {"text": text.strip(), "problems": check_note(text, facts, verdict), "tier": tier,
            "label": label}
