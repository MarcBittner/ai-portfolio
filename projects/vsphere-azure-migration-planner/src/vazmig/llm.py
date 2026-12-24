"""Model calls through an OpenAI-compatible gateway. Rules plan; the model reads owner notes and writes the summary."""

from __future__ import annotations

import json
import os
import re
import urllib.request

TIMEOUT = 45
NOTE_SYSTEM = ("A server is being considered for a move from an on-premises data center to Azure. Read the owner's note. "
               "Decide whether it ties the server to the building (local hardware, devices wired or talking to it on site, "
               "a delay a WAN link cannot meet). Reply with JSON only: "
               '{"verdict": "stay" | "move" | "unsure", "quote": "words copied exactly from the note", '
               '"why": "one short sentence"}')
SUMMARY_SYSTEM = ("You write a three sentence summary of one migration wave for a change review board. Use only the facts given. "
                  "Do not add machine names or numbers that are not in the facts. No greeting, no list.")


def enabled() -> bool:
    return bool(os.environ.get("LLM_GATEWAY_URL"))


def _call(system: str, user: str, max_tokens: int, visitor: str) -> tuple[str, str]:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                         "max_tokens": max_tokens, "temperature": 0}).encode(),
        headers={"content-type": "application/json", "user-agent": "vazmig/0.1", "x-visitor-id": visitor})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 - operator-set URL
        body = json.loads(resp.read())
    if str(body.get("x_tier", "")) == "offline":
        return "", str(body.get("x_label", ""))
    return body["choices"][0]["message"]["content"].strip(), str(body.get("x_label", "")).split(" - ")[0]


def _squash(text: str) -> str:
    return " ".join(text.lower().split())


def check_note(reply: str, note: str) -> dict | None:
    match = re.search(r"\{.*\}", reply, re.S)
    if not match:
        return None
    try:
        data = json.loads(match.group(0))
        verdict, why = str(data["verdict"]).lower(), str(data["why"])
        quote = str(data["quote"]).strip(" .\"'")
    except (ValueError, KeyError, TypeError):
        return None
    if verdict not in ("stay", "move", "unsure") or not quote or _squash(quote) not in _squash(note):
        return None
    return {"verdict": verdict, "quote": quote, "why": why[:240]}


def read_note(note: str, visitor: str = "") -> dict:
    none = {"verdict": "unsure", "quote": "", "why": "", "by": "no model"}
    if not enabled():
        return none | {"why": "No model is connected. Read the note yourself and decide."}
    try:
        reply, label = _call(NOTE_SYSTEM, note, 120, visitor)
    except Exception:  # any gateway failure leaves the decision with the person
        return none | {"why": "The model did not answer. Read the note yourself and decide."}
    checked = check_note(reply, note)
    if not checked:
        return none | {"why": "The model's answer did not quote the note, so it was thrown away. Decide yourself."}
    return checked | {"by": label or "model"}


def grounded(reply: str, facts: str, names: list[str]) -> bool:
    if not reply.strip() or len(reply) > 900:
        return False
    if not set(re.findall(r"\d+", reply)) <= set(re.findall(r"\d+", facts)):
        return False
    return not any(n in reply and n not in facts for n in names)


def summarise(facts: str, names: list[str], visitor: str = "") -> dict:
    fallback = {"text": facts, "by": "rules, no model"}
    if not enabled():
        return fallback | {"why": "No model is connected, so these are the plain facts."}
    try:
        text, label = _call(SUMMARY_SYSTEM, facts, 220, visitor)
    except Exception:  # any gateway failure ends in the plain facts
        return fallback | {"why": "The model did not answer, so these are the plain facts."}
    if not grounded(text, facts, names):
        return fallback | {"why": "The model's text added a number or a machine, so it was thrown away."}
    return {"text": text, "by": label or "model", "why": ""}
