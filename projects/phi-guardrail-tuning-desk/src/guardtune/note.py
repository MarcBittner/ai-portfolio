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
_calls: list[float] = []
_calls_lock = threading.Lock()


def must_name(rule: Rule) -> str:
    """The word a note has to contain for this rule to count as disclosed."""
    if rule.kind == "pii":
        return rule.name.split("_")[-1].lower()
    return rule.name.replace("_", " ").lower()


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
        "changes": [f"{', '.join(g.routes)}: {plain(ws.rules[k])} from {ws.rules[k].setting.level or ''}"
                    f"{ws.rules[k].setting.describe() if ws.rules[k].setting.threshold is not None else ''}"
                    f" to {s.level or s.describe()}" for g in draft for k, s in g.changes(ws).items()],
    }


def template(f: dict) -> str:
    left = f["released questions whose answer nobody has checked"]
    risk = (f"In the replay {f['harmful requests let through']} harmful requests get through and "
            f"{f['requests with an identifier in clear text']} show an identifier in clear text.")
    test = (f"{left} released questions have no checked answer yet. They have to run in the test account before "
            "production." if left else "Every released question has a checked answer from the test account.")
    changes = "\n".join(f"- {c}" for c in f["changes"])
    return (f"We are asking you to review a change to the AI guardrail.\n\n"
            f"Today it stops {f['real work stopped today']} pieces of real work in {f['requests replayed']} recorded "
            f"requests. The change frees {f['real work freed']} and leaves {f['real work still stopped']} stopped.\n\n"
            f"What gets looser:\n{changes}\n\n{risk} {test}\n\n"
            "This is a replay of recorded traffic. It says nothing about wording we have not seen.")


def problems(text: str, f: dict, ws: Workspace, draft: list[Group]) -> list[str]:
    out = []
    allowed = set(re.findall(r"\d+(?:\.\d+)?", " ".join(f["changes"])))
    allowed |= {str(v) for v in f.values() if isinstance(v, int)}
    strange = [n for n in re.findall(r"\d+(?:\.\d+)?", text) if n not in allowed]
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
    r = httpx.post(f"{base}/v1/chat/completions", json=body, timeout=float(os.environ.get("LLM_TIMEOUT", "25")))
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
    return {"text": text, "by": "model", "why": "Every number and every loosened rule in it was checked by code."}
