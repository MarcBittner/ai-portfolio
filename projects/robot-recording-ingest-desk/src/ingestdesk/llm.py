"""Model calls through the shared LLM gateway. Code decides, the model reads: a column meaning must be one of the
allowed words, a drafted question must be a short question that names the stream."""

from __future__ import annotations

import json
import os
import re
import urllib.request

from .plan import SEMANTICS

TIMEOUT = 75
SEM_SYSTEM = "You label one sensor-log column. Answer with exactly one word from: " + ", ".join(SEMANTICS) + ". If none fits answer none."
ASK_SYSTEM = ("You are an engineer starting work with a robotics customer. Write ONE question (under 25 words) to the customer's "
              "engineer about the data issue. The question must contain the file name exactly as given. Reply with the question only.\n"
              "Example:\nFile: gripper.csv\nIssue (gap): 12 samples missing at +800 ms\n"
              "Question: Why are 12 samples missing from gripper.csv at +800 ms: a network drop or a restart?")


def enabled() -> bool:
    return bool(os.environ.get("LLM_GATEWAY_URL"))


def call(system: str, user: str, max_tokens: int, visitor: str = "") -> tuple[str, str, str]:
    url = os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions"
    req = urllib.request.Request(
        url, data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                              "max_tokens": max_tokens, "temperature": 0}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 - operator-set URL
        body = json.loads(resp.read())
    return (body["choices"][0]["message"]["content"].strip(), str(body.get("x_tier", "")), str(body.get("x_label", "")))


def failure_note(exc: Exception) -> str:
    code = getattr(exc, "code", None)
    return "gateway visitor limit reached, template kept" if code == 429 else f"gateway error: {type(exc).__name__}"


def sem_prompt(stream: str, col: str, sample: list) -> str:
    return f"Stream file: {stream}\nColumn: {col}\nFirst values: {', '.join(str(v) for v in sample[:5])}"


def one_semantic(reply: str) -> str | None:
    words = re.findall(r"[a-z_]+", reply.lower())
    return words[0] if words and words[0] in SEMANTICS else None


def ask_prompt(stream: str, kind: str, detail: str) -> str:
    return f"File: {stream}\nIssue ({kind}): {detail}\nQuestion:"


def valid_question(reply: str, stream: str, detail: str) -> bool:
    line = reply.strip()
    cols = re.findall(r"[A-Za-z_][\w.]*", detail.split(":")[0])
    names = {stream.lower(), stream.rsplit(".", 1)[0].lower(), *(c.lower() for c in cols if "_" in c)}
    return bool(line) and "\n" not in line and line.endswith("?") and len(line.split()) <= 40 and any(n in line.lower() for n in names)
