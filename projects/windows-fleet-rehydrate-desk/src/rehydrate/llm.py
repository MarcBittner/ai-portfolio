"""The two model calls, through the shared LLM gateway. Both answers are validated by code."""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request

from .diagnose import CAUSES
from .spec import ROLES, SIZES

TIMEOUT = 90
QUEUE_WAIT = 60
INTAKE_SYSTEM = (
    "Turn a description of a Windows server workload into JSON. Keys: name, role, windows, instance_type, "
    f"min_size, max_size, data_gb, port, patch_day. role is one of {', '.join(ROLES)}. instance_type is one of "
    f"{', '.join(SIZES)}. Leave out any key the text does not state or imply. Reply with JSON only.")
TRIAGE_SYSTEM = (
    "You troubleshoot Windows servers on AWS. Pick the single most likely cause and the one evidence line that "
    "supports it. Causes: " + "; ".join(f"{k} = {v[0]}" for k, v in CAUSES.items()) +
    ". If the evidence does not support any, reply 'unknown'. Reply exactly as: cause | L<number>")


def enabled() -> bool:
    return bool(os.environ.get("LLM_GATEWAY_URL"))


def call(system: str, user: str, max_tokens: int, visitor: str) -> tuple[str, str, str]:
    url = os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions"
    req = urllib.request.Request(
        url, data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                              "max_tokens": max_tokens, "temperature": 0}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor})
    deadline = time.monotonic() + QUEUE_WAIT
    while True:
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 - operator-set URL
                body = json.loads(resp.read())
            break
        except urllib.error.HTTPError as exc:
            # Only a full queue is worth waiting for; a spent visitor allowance is not.
            if exc.code != 429 or b'"retryable"' not in exc.read() or time.monotonic() > deadline:
                raise
            time.sleep(8)
    return (body["choices"][0]["message"]["content"].strip(), str(body.get("x_tier", "")), str(body.get("x_label", "")))


def intake(text: str, visitor: str) -> tuple[str, str, str]:
    return call(INTAKE_SYSTEM, text, 120, visitor)


def triage(visitor: str):
    if not enabled():
        return None

    def ask(ticket: str, evidence: dict[str, str]) -> tuple[str, str, str]:
        lines = "\n".join(f"{k}: {v}" for k, v in evidence.items())
        return call(TRIAGE_SYSTEM, f"Ticket: {ticket}\nEvidence:\n{lines}", 24, visitor)
    return ask
