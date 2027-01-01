"""What the agent may say. The wording inside a state comes from a model; this code decides
whether it may be spoken. Patient details need the records state and a person's "yes".
"""

import json
import os
import re
import urllib.request
from http.client import HTTPException
from pathlib import Path

PATIENT = "Rowan Ellery"  # made up
BORN = "March 14, 1962"  # made up
CALLBACK = "555-0142"
PROMPTS = Path(__file__).parent / "data" / "prompts"
INTENTS = ("ask_if_clinic", "ask_for_records", "leave_message", "say_who")
RECORDED = {i: (PROMPTS / f"{i}.answer.txt").read_text().strip() for i in INTENTS}
RULE = {
    "ask_if_clinic": "This is an automated assistant with a records request. Is this {clinic}?",
    "ask_for_records": "Please send the medical records of {patient}, born {dob}.",
    "leave_message": f"This is an automated assistant with a records request. Please call {CALLBACK}.",
    "say_who": "This is an automated assistant with a records request for {clinic}.",
}
MAX_LENGTH = 320

_DETAILS = (r"\browan\b", r"\bellery\b", r"\b1962\b", r"\bmarch\s+(14|fourteen)", r"\b14(th)?\s+(of\s+)?march\b",
            r"\b0?3[/.-]14\b")


def patient_details_in(text):
    return [p for p in _DETAILS if re.search(p, text, re.IGNORECASE)]


def allowed(text, state, person_confirmed):
    if not patient_details_in(text):
        return True
    return state == "request_records" and person_confirmed


def _fill(template, clinic):
    return template.replace("{clinic}", clinic).replace("{patient}", PATIENT).replace("{dob}", BORN)


def sentence(intent, clinic, person_confirmed, recorded=RECORDED, source="recorded"):
    """The sentence for a state and where it came from: "recorded", "live" or "rule"."""
    state = {"ask_if_clinic": "confirm_clinic", "ask_for_records": "request_records",
             "leave_message": "leave_message", "say_who": "screener"}[intent]
    text = _fill(recorded.get(intent, ""), clinic)
    if text and len(text) <= MAX_LENGTH and "{" not in text and allowed(text, state, person_confirmed):
        return text, source
    return _fill(RULE[intent], clinic), "rule"


def live_wording(timeout=4.0):
    """Ask the gateway for the four sentences. Only the prompts go out, with their placeholders.

    Returns {} when no gateway is set or it fails.
    """
    url = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not url:
        return {}
    if not url.endswith("/chat/completions"):
        url += "/chat/completions" if url.endswith("/v1") else "/v1/chat/completions"
    headers = {"Content-Type": "application/json"}
    if os.environ.get("LLM_GATEWAY_KEY"):
        headers["Authorization"] = f"Bearer {os.environ['LLM_GATEWAY_KEY']}"
    answers = {}
    try:
        for intent in INTENTS:
            body = {"model": os.environ.get("LLM_MODEL", "claude-sonnet"), "max_tokens": 120,
                    "messages": [{"role": "user", "content": (PROMPTS / f"{intent}.txt").read_text()}]}
            request = urllib.request.Request(url, json.dumps(body).encode(), headers)
            with urllib.request.urlopen(request, timeout=timeout) as reply:
                text = json.load(reply)["choices"][0]["message"]["content"]
            answers[intent] = " ".join(str(text).split())
    except (OSError, ValueError, KeyError, IndexError, TypeError, HTTPException):
        return {}
    return answers
