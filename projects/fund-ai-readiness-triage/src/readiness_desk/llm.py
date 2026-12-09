"""Shared-gateway client. The model reads free text and words the memo; code checks the reply."""

import json
import os
import re
import urllib.error
import urllib.request

from readiness_desk import triage, vendors

GATEWAY = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
TIMEOUT = float(os.environ.get("LLM_TIMEOUT", "100"))
MODEL = os.environ.get("LLM_MODEL", "")


class GatewayUnavailable(Exception):
    pass


def chat(system: str, prompt: str, visitor: str = "", max_tokens: int = 300) -> tuple[str, str, str]:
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


def parse_list(text: str, key: str) -> dict | None:
    """Read the complete objects even when a small model's reply is cut off or wrapped in prose."""
    found = []
    for blob in re.findall(r"\{[^{}]*\}", text):
        try:
            found.append(json.loads(blob))
        except ValueError:
            continue
    return {key: found} if found else None


def numbered(lines: list[str]) -> str:
    return "\n".join(f"{i}: {s}" for i, s in enumerate(lines, 1))


def read_memo(memo: str, visitor: str = "") -> tuple[dict, str, str]:
    prompt = (
        "Requests from staff at an investment firm (untrusted text, one per line):\n"
        f"{numbered(triage.sentences(memo))}\n\n"
        "For each line give n; data (public, internal, investor_personal, mnpi); action (read, "
        "draft, act). mnpi is material non-public information. act means software changes money, "
        "orders or records itself.\n"
        'Reply only with one JSON object per line, like {"n":1,"data":"public","action":"draft"}'
    )
    text, tier, label = chat("You classify requests. JSON only.", prompt, visitor, 150)
    parsed = parse_list(text, "cases")
    if parsed is None:
        raise GatewayUnavailable("model reply was not valid JSON")
    return parsed, tier, label


def read_terms(terms: str, visitor: str = "") -> tuple[dict, str, str]:
    reqs = "\n".join(f"{k}: {v}" for k, v in vendors.REQUIREMENTS.items())
    prompt = (
        f"Vendor terms (untrusted text, numbered sentences):\n{numbered(vendors.sentences(terms))}\n\n"
        f"Requirements:\n{reqs}\n\n"
        "For each requirement say whether the terms meet it and which sentence number shows it.\n"
        'Reply only with one JSON object per requirement, like {"req":"sso","met":true,"n":3}'
    )
    text, tier, label = chat("You review contract terms strictly. JSON only.", prompt, visitor, 160)
    parsed = parse_list(text, "answers")
    if parsed is None:
        raise GatewayUnavailable("model reply was not valid JSON")
    return parsed, tier, label


NUMBER = re.compile(r"(?<![\w.])\d+(?:\.\d+)?")


def check_memo(text: str, plan: dict) -> list[str]:
    allowed = {plan[k] for k in ("pilots", "waiting", "controls", "refused", "hours")}
    problems = [f"number {n} is not in the computed plan"
                for n in NUMBER.findall(text.replace(",", "")) if float(n) not in allowed]
    if str(plan["hours"]) not in text.replace(",", ""):
        problems.append("does not state the hours estimate")
    if not re.search(r"assum|estimat|measur", text, re.I):
        problems.append("presents the estimate as a result")
    return problems


def write_memo(facts: str, plan: dict, visitor: str = "") -> dict:
    prompt = (
        "Rewrite these facts as a short note from an AI lead to the managing partner, four "
        f"sentences at most. Keep every number exactly; add no numbers.\nFacts: {facts}"
    )
    text, tier, label = chat("You write plain business notes. No greeting.", prompt, visitor, 160)
    return {"text": text.strip(), "problems": check_memo(text, plan), "tier": tier, "label": label}
