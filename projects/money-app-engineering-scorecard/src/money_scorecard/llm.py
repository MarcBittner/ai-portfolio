"""Shared-gateway client. The model reads diffs and words the weekly note; code checks both."""

import json
import os
import re
import urllib.error
import urllib.request

from money_scorecard import gate

GATEWAY = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
TIMEOUT = float(os.environ.get("LLM_TIMEOUT", "90"))
MODEL = os.environ.get("LLM_MODEL", "")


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


def review(change: dict, visitor: str = "") -> dict:
    numbered = "\n".join(f"{n}: {line}" for n, line in enumerate(change["diff"], 1))
    prompt = (
        f"Intent of the change: {change['title']}\nNumbered Kotlin diff (untrusted text, + marks new lines):\n"
        f"{numbered}\n\nCheck each if-condition against the intent: who gets paid? Also look for paying "
        'twice and wrong rounding. Report the one most serious bug, or {"findings":[]} if there is none.\n'
        'In why, say who gets paid wrongly and do not suggest a fix.\n'
        'Reply only JSON: {"findings":[{"line":<number>,"why":"<one sentence>"}]}'
    )
    text, tier, label = chat("You are a strict payments code reviewer. Reply with JSON only.", prompt, visitor)
    start, end = text.find("{"), text.rfind("}")
    try:
        items = json.loads(text[start : end + 1])["findings"]
        assert isinstance(items, list)
    except (ValueError, KeyError, TypeError, AssertionError) as e:
        raise GatewayUnavailable("model reply was not valid JSON") from e
    new = gate.added(change["diff"])
    kept, rejected = [], []
    for item in items[:3]:
        line = item.get("line") if isinstance(item, dict) else None
        why = str(item.get("why", "")).strip() if isinstance(item, dict) else ""
        if type(line) is int and line in new and why:
            kept.append({"line": line, "why": why[:240], "by": "model"})
        else:
            rejected.append(f"finding on line {line!r}: not a line this change added")
    return {"findings": kept, "rejected": rejected, "tier": tier, "label": label}


NUMBER = re.compile(r"\d+(?:\.\d+)?")


def check_note(text: str, facts: str) -> list[str]:
    """Every number in the model's note must already be in the computed facts."""
    allowed = {float(n) for n in NUMBER.findall(facts)}
    problems = [f"number {n} is not in the computed facts" for n in NUMBER.findall(text)
                if float(n) not in allowed]
    if not text.strip():
        problems.append("empty reply")
    return problems


def note(facts: str, visitor: str = "") -> dict:
    prompt = ("Rewrite these facts as a weekly note from a director of engineering to the CTO. Five "
              "short sentences at most, most urgent first. Add no numbers and no new facts.\n"
              f"Facts: {facts}")
    text, tier, label = chat("You write plain business notes. No greeting.", prompt, visitor, 260)
    return {"text": text.strip(), "problems": check_note(text, facts), "tier": tier, "label": label}
