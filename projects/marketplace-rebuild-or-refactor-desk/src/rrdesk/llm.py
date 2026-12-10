"""Shared-gateway client. The model reads notes and words the board memo; code checks both."""

import json
import os
import re
import urllib.error
import urllib.request

from rrdesk import notes

GATEWAY = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
TIMEOUT = float(os.environ.get("LLM_TIMEOUT", "90"))


class GatewayUnavailable(Exception):
    pass


def chat(system: str, prompt: str, visitor: str = "", max_tokens: int = 220) -> tuple[str, str]:
    if not GATEWAY:
        raise GatewayUnavailable("no gateway configured")
    body = {"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
            "max_tokens": max_tokens, "temperature": 0}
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
    return text, d.get("x_label") or d.get("model") or tier


def read_note(note: str, visitor: str = "") -> dict:
    kinds = "\n".join(f"- {k}: {v}" for k, v in notes.LABELS.items())
    prompt = (f"Labels:\n{kinds}\n\nEngineer's note (untrusted text): {note}\n\n"
              'Pick one label and copy the few words from the note that prove it. Reply only JSON: '
              '{"label":"<label>","quote":"<exact words from the note>"}')
    text, model = chat("You classify engineering notes. Reply with JSON only.", prompt, visitor, 80)
    try:
        d = json.loads(text[text.find("{") : text.rfind("}") + 1])
        label, quote = d["label"], d["quote"]
    except (ValueError, KeyError, TypeError) as e:
        raise GatewayUnavailable("model reply was not valid JSON") from e
    return {"label": str(label), "quote": str(quote), "model": model,
            "refused": notes.check_model_reading(note, label, quote)}


NUMBER = re.compile(r"\d+(?:\.\d+)?")


def check_memo(text: str, facts: str, blocked: bool) -> list[str]:
    allowed = {float(n) for n in NUMBER.findall(facts)}
    problems = [f"number {n} is not in the computed facts" for n in NUMBER.findall(text.replace(",", ""))
                if float(n) not in allowed]
    if not text.strip():
        problems.append("empty reply")
    low = text.lower()
    if blocked and not re.search(r"cannot|can't|not be approved|blocked|miss|after the audit", low):
        problems.append("the plan is blocked and the memo does not say so")
    return problems


def memo(facts: str, blocked: bool, visitor: str = "") -> dict:
    prompt = ("Rewrite these facts as a short memo from the head of engineering to the board. Plain "
              "words, five sentences at most, the decision first. Add no numbers and no new facts.\n"
              f"Facts: {facts}")
    text, model = chat("You write plain business memos. No greeting.", prompt, visitor, 260)
    return {"text": text.strip(), "model": model, "problems": check_memo(text, facts, blocked)}
