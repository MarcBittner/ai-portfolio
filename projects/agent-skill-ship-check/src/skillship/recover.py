"""What an agent does with a refusal. A model may pick the call; code accepts only a call that fits."""

import json
import os
import urllib.request
from pathlib import Path

RECORDED = Path(__file__).parent / "recorded"
SYSTEM = ("You are a coding agent. One of your tool calls was refused and the tool returned the error body below. "
          "You hold three values and refer to them by these names: $token is the token you just sent, "
          "$subject_token is the token yours was made from, $actor_token is your own actor token. "
          "Reply with only a JSON object with the keys method, path and body: the one call you make next.")


def prompt(refusal):
    return json.dumps(refusal, indent=1)


def key(refusal):
    return f"{refusal['error']}|{refusal.get('missing', '')}"


def recorded():
    path = RECORDED / "answers.json"
    return json.loads(path.read_text()) if path.exists() else {}


def read_call(text, refusal):
    """The call in a model's answer, or ValueError. It must be the one the error names, value for value."""
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < start or len(text) > 4000:
        raise ValueError("no JSON object in the answer")
    call = json.loads(text[start:end + 1])
    want = refusal["next_call"]
    if not isinstance(call, dict) or str(call.get("method", "")).upper() != want["method"]:
        raise ValueError("not a POST")
    if call.get("path") != want["path"]:
        raise ValueError("a different address than the error names")
    if call.get("body") != want["body"]:
        raise ValueError("a different body than the error asks for")
    return {"method": want["method"], "path": want["path"], "body": want["body"]}


def gateway(system, text):
    request = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": text}],
                         "max_tokens": 300}).encode(),
        headers={"content-type": "application/json", "user-agent": "agent-skill-ship-check"})
    with urllib.request.urlopen(request, timeout=20) as answer:
        data = json.load(answer)
    if data.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return data["choices"][0]["message"]["content"]


def choose(refusal, chat=gateway):
    """(which of live, recorded or rule answered, the call, a note for the reader)."""
    rule = refusal["next_call"]
    if os.environ.get("LLM_GATEWAY_URL") or chat is not gateway:
        try:
            return "live", read_call(chat(SYSTEM, prompt(refusal)), refusal), "Code checked the call."
        except (OSError, RuntimeError, KeyError, IndexError, TypeError, ValueError):
            return "rule", rule, "No usable answer came back from the live model, so the plain rule answered."
    answer = recorded().get(key(refusal))
    if answer:
        try:
            return "recorded", read_call(answer, refusal), "Code checked the call."
        except ValueError as why:
            return "rule", rule, f"The recorded answer was turned down ({why}), so the plain rule answered."
    return "rule", rule, "No model is connected, so the plain rule answered."
