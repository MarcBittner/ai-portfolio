"""Shared-gateway client. The model words the leadership note; code checks every number it uses."""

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


def check_note(text: str, ev: dict, ids: set[str]) -> list[str]:
    allowed = {ev["hours_saved_week"], ev["support_hours_week"], ev["capacity_hours_week"],
               ev["users"], abs(ev["net_hours_week"]), ev["slots"], ev["slots_available"]}
    problems = [f"number {n} is not in the computed plan" for n in NUMBER.findall(text)
                if float(n) not in allowed]
    problems += [f"unknown solution {i}" for i in re.findall(r"\bS\d+\b", text) if i not in ids]
    if ev["blocked"] and not re.search(r"cannot|can't|blocked|not (go|proceed)", text, re.I):
        problems.append("does not say the plan is blocked")
    if not (ev["within_capacity"] and ev["within_slots"]) and re.search(r"\bfits\b|within (the )?capacity", text, re.I):
        problems.append("says it fits, but it is over slots or support capacity")
    return problems


def note(facts: str, ev: dict, ids: set[str], visitor: str = "") -> dict:
    prompt = ("Rewrite these facts as a short, direct note from a delivery lead to the change board and executive "
              "team, four sentences at most. Keep every number and solution id exactly; add no "
              f"numbers.\nFacts: {facts}")
    text, tier, label = chat("You write plain business notes. No greeting.", prompt, visitor)
    return {"text": text.strip(), "problems": check_note(text, ev, ids), "tier": tier, "label": label}
