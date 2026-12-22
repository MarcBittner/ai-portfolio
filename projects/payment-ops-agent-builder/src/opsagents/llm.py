"""The model restates the evidence; code adds the decision. A note with a new number, "no" or opinion is dropped."""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request

SYSTEM = ("Restate these findings for a payment operations analyst in at most two short sentences. "
          "Use only what is written. Do not recommend or decide anything.")
_NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")
_NEGATION = re.compile(r"\b(no|not|never|without|none|cannot)\b|n't\b", re.I)
_OPINION = re.compile(r"\b(propos\w*|recommend\w*|should|rule|approv\w*|declin\w*)\b", re.I)


def findings(result: dict) -> str:
    """System records only: the customer's message is a claim, and the model repeats claims as facts."""
    return " ".join(s["evidence"] for s in result["steps"] if s["ok"] and s["tool"] != "support.read_ticket")


def decision(result: dict) -> str:
    return f"Proposed: {result['outcome_label'].lower()}. {result['why'].rstrip('.')}."


def template(result: dict) -> str:
    return f"{findings(result)} {decision(result)}"


def _numbers(text: str) -> set[float]:
    return {float(n.replace(",", "")) for n in _NUMBER.findall(text)}


def check(note: str, result: dict) -> str | None:
    """Return why the model's restatement is rejected, or None."""
    source = findings(result)
    if not 20 <= len(note) <= 500:
        return "wrong length"
    if _numbers(note) - _numbers(source):
        return "it states a number that is not in the evidence"
    if _NEGATION.search(note) and not _NEGATION.search(source):
        return "it denies something the evidence does not"
    if _OPINION.search(note):
        return "it gives an opinion on the decision"
    return None


def ask(prompt: str, visitor: str, timeout: float = 12) -> tuple[str, str]:
    base = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not base:
        raise RuntimeError("no model is configured")
    body = {"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}],
            "max_tokens": 80}
    req = urllib.request.Request(base + "/v1/chat/completions", data=json.dumps(body).encode(), method="POST",
                                 headers={"content-type": "application/json", "x-visitor-id": visitor,
                                          "user-agent": "ops-agent-demo"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310 - operator-set URL
        data = json.loads(resp.read().decode())
    if data.get("x_tier") == "offline":
        raise RuntimeError("the model is offline")
    return data["choices"][0]["message"]["content"].strip(), data.get("x_label") or data.get("model", "model")


def case_note(result: dict, visitor: str) -> dict:
    try:
        note, model = ask(findings(result), visitor)
    except (RuntimeError, urllib.error.URLError, OSError, ValueError, KeyError, IndexError) as exc:
        return {"text": template(result), "source": "template",
                "reason": str(exc) if isinstance(exc, RuntimeError) else "the model did not answer"}
    reason = check(note, result)
    if reason:
        return {"text": template(result), "source": "template", "reason": f"model note rejected: {reason}"}
    return {"text": f"{note} {decision(result)}", "source": model, "reason": None}
