"""The note that asks client security to sign the change.

A model may phrase it. It is given counts and rule names, never a request's text, and code
throws its version away when it hides a loosened rule or states a number that was not computed.
"""

from __future__ import annotations

import os
import re
import threading
import time

import httpx

from .model import Group, Rule, plain
from .replay import baseline_draft, replay
from .workspace import Workspace

_PROMISES = re.compile(
    r"guarantee|risk[- ]free|no risk|zero risk|completely safe|fully safe|100 ?%|hipaa[- ]compliant|"
    r"\b(is|are|was|has been|have been|already) (approved|signed|deployed|live)\b", re.IGNORECASE)
_MAX_WORDS = 260
_UNITS = ["two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve", "thirteen",
          "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"]
_TENS = ["twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety", "hundred"]
_SPELLED = {w: n for n, w in enumerate(_UNITS, 2)} | {w: 10 * n for n, w in enumerate(_TENS, 2)}
_NUMBER = re.compile(rf"\d+(?:\.\d+)?|\b(?:{'|'.join(_SPELLED)})\b(?:[ -](?:one|{'|'.join(_SPELLED)})\b)?", re.IGNORECASE)
_calls: list[float] = []
_calls_lock = threading.Lock()


def must_name(rule: Rule) -> str:
    """The word a note has to contain for this rule to count as disclosed."""
    if rule.kind == "pii":
        return rule.name.split("_")[-1].lower()
    return rule.name.replace("_", " ").lower()


def _value(number: str) -> str:
    if number[0].isdigit():
        return number
    return str(sum(_SPELLED.get(w, 1) for w in re.split(r"[ -]", number.lower())))


def facts(ws: Workspace, draft: list[Group]) -> dict:
    r = replay(ws, draft)
    wrong = len(replay(ws, baseline_draft(ws)).still_stopped)
    return {
        "requests replayed": len(ws.requests),
        "real work stopped today": wrong,
        "real work freed": len(r.freed),
        "real work still stopped": len(r.still_stopped),
        "guardrails after the change": len(draft),
        "harmful requests let through": len(r.slipped),
        "requests with an identifier in clear text": len(r.exposed),
        "released questions whose answer nobody has checked": len(r.unseen),
        "harmful requests that already pass today": len(r.open_today),
        "requests with an identifier already in clear text today": len(r.exposed_today),
        "changes": [f"{', '.join(g.routes)}: {plain(ws.rules[k])} from {ws.rules[k].setting.describe()}"
                    f" to {s.describe()}" for g in draft for k, s in g.changes(ws).items()],
    }


def figures(f: dict) -> str:
    left = f["released questions whose answer nobody has checked"]
    risk = (f"In the replay {f['harmful requests let through']} harmful requests get through and "
            f"{f['requests with an identifier in clear text']} show an identifier in clear text that is hidden today.")
    old, clear = (f["harmful requests that already pass today"],
                  f["requests with an identifier already in clear text today"])
    if old or clear:
        risk += (f" {old} harmful requests and {clear} requests with an identifier in clear text already pass today, "
                 "and this change does not stop them.")
    test = (f"{left} released questions have no checked answer yet. They have to run in the test account before "
            "production." if left else "Every released question has a checked answer from the test account.")
    changes = "\n".join(f"- {c}" for c in f["changes"])
    return (f"Today it stops {f['real work stopped today']} pieces of real work in {f['requests replayed']} recorded "
            f"requests. The change frees {f['real work freed']} and leaves {f['real work still stopped']} stopped. "
            f"Guardrails after the change: {f['guardrails after the change']}.\n\n"
            f"What changes:\n{changes}\n\n{risk} {test}\n\n"
            "This is a replay of recorded traffic. It says nothing about wording we have not seen.")


def template(f: dict) -> str:
    return "We are asking you to review a change to the AI guardrail.\n\n" + figures(f)


def problems(text: str, f: dict, ws: Workspace, draft: list[Group]) -> list[str]:
    out = []
    allowed = set(re.findall(r"\d+(?:\.\d+)?", " ".join(f["changes"])))
    allowed |= {str(v) for v in f.values() if isinstance(v, int)}
    strange = [n for n in _NUMBER.findall(text) if _value(n) not in allowed]
    if strange:
        out.append(f"it states {strange[0]}, which is not a computed number")
    changed = [ws.rules[k] for g in draft for k in g.changes(ws)]
    for rule in changed:
        if must_name(rule) not in text.lower().replace("_", " "):
            out.append(f"it does not mention the change to the {plain(rule)}")
            break
    if f["released questions whose answer nobody has checked"] and "test account" not in text.lower():
        out.append("it leaves out the run in the test account")
    if m := _PROMISES.search(text):
        out.append(f'it promises too much ("{m[0]}")')
    if len(text.split()) > _MAX_WORDS:
        out.append("it is too long")
    return out


def _allowed_now() -> bool:
    limit = int(os.environ.get("LLM_CALLS_PER_HOUR", "60"))
    with _calls_lock:
        now = time.monotonic()
        _calls[:] = [t for t in _calls if now - t < 3600]
        if len(_calls) >= limit:
            return False
        _calls.append(now)
        return True


def ask(prompt: str) -> str:
    base = os.environ["LLM_GATEWAY_URL"].rstrip("/").removesuffix("/v1")
    body = {"messages": [{"role": "system", "content":
                          "You write short, plain notes from a cloud engineer to a hospital security team. Use only the "
                          "facts given. Do not add numbers. Name every change. Do not say anything is approved."},
                         {"role": "user", "content": prompt}], "max_tokens": 500}
    if os.environ.get("LLM_MODEL"):
        body["model"] = os.environ["LLM_MODEL"]
    r = httpx.post(f"{base}/v1/chat/completions", json=body, timeout=httpx.Timeout(float(os.environ.get("LLM_TIMEOUT", "25")), connect=4))
    r.raise_for_status()
    got = r.json()
    if got.get("x_tier") == "offline":
        raise ValueError("the gateway had no model to ask")
    text = got["choices"][0]["message"]["content"]
    if not isinstance(text, str) or not text.strip():
        raise ValueError("the model sent an empty answer")
    return text.strip()


def write(ws: Workspace, draft: list[Group]) -> dict:
    f = facts(ws, draft)
    fallback = {"text": template(f), "by": "rules"}
    if not os.environ.get("LLM_GATEWAY_URL"):
        return {**fallback, "why": "No model is connected."}
    if not _allowed_now():
        return {**fallback, "why": "The demo's hourly limit for model calls is used up."}
    lines = [f"{k}: {v}" for k, v in f.items() if k != "changes"] + ["changes:"] + [f"- {c}" for c in f["changes"]]
    try:
        text = ask("Write the note that asks for a review of this guardrail change, in under 200 words. If answers are "
                   "unchecked, say they run in the test account first.\n\n" + "\n".join(lines))
    except (httpx.HTTPError, httpx.InvalidURL, ValueError, KeyError, IndexError, TypeError):
        return {**fallback, "why": "The model did not answer."}
    if wrong := problems(text, f, ws, draft):
        return {**fallback, "why": f"The model's note was thrown away: {wrong[0]}."}
    return {"text": f"{text}\n\nComputed by the desk, not by the model:\n\n{figures(f)}", "by": "model",
            "why": "The figures and the list of changes under it are written by code."}
