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


def check_ask(text: str) -> list[str]:
    """The model words the ask only: figures stay in the code-written summary."""
    problems = []
    if re.search(r"\d", text):
        problems.append("states a number; figures come only from code")
    if not 20 <= len(text) <= 600:
        problems.append("empty or too long")
    if re.search(r"guarantee|will save|proven", text, re.I):
        problems.append("promises a result")
    return problems


def write_ask(plan: dict, visitor: str = "") -> dict:
    steps = "; ".join(s for s in plan["days_30"] if not re.match(r"U\d", s)) or "run the first pilots"
    pilots = "; ".join(re.sub(r"^U\d+ ", "", s) for s in plan["days_30"] if re.match(r"U\d", s))
    prompt = (
        "You are the AI lead. In two plain sentences, ask the managing partner to approve this "
        "month's work and say what risk it reduces. Use no numbers and promise no savings.\n"
        f"Work: {steps}. Pilots: {pilots or 'none until the controls exist'}."
    )
    text, tier, label = chat("You write plain business notes. No greeting.", prompt, visitor, 120)
    text = text.strip().strip('"')
    return {"text": text, "problems": check_ask(text), "tier": tier, "label": label}
