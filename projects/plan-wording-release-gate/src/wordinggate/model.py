"""Client for an OpenAI-compatible chat address. The model words an answer. Code decides whether the reader may see it."""
from __future__ import annotations

import http.client
import json
import os
import re
import urllib.request

SYSTEM = ("You word answers for a benefits call desk. Use only the passage. Reply with JSON only: "
          '{"quote": "<one sentence or row copied exactly from the passage>", "answer": "<at most 40 words>"}. '
          "Keep each amount, limit and condition of the passage. Write numbers as digits. Add nothing.")
NUMBER = re.compile(r"\$?\d+(?:,\d{3})*(?:\.\d+)?%?")  # with its sign: $20 is not 20%
SPELLED = re.compile(r"\b(two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|twenty|thirty|forty|fifty|"
                     r"sixty|ninety|hundred|thousand|half|unlimited)\b", re.I)
CONDITIONS = ("prior authorization", "deductible", "waived", "except", "not covered", "does not apply", "only", "nothing")


class Unavailable(RuntimeError):
    pass


def configured() -> bool:
    return bool(os.environ.get("LLM_GATEWAY_URL"))


def gateway(system: str, prompt: str, visitor: str) -> tuple[str, str]:
    body = {"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
            "max_tokens": 220, "temperature": 0}
    if os.environ.get("LLM_MODEL"):
        body["model"] = os.environ["LLM_MODEL"]
    headers = {"content-type": "application/json", "x-visitor-id": visitor[:64]}
    if os.environ.get("LLM_API_KEY"):
        headers["authorization"] = "Bearer " + os.environ["LLM_API_KEY"]
    try:
        req = urllib.request.Request(os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
                                     data=json.dumps(body).encode(), headers=headers)
        with urllib.request.urlopen(req, timeout=float(os.environ.get("LLM_TIMEOUT", "25"))) as r:
            d = json.load(r)
        if d.get("x_tier") == "offline":
            raise Unavailable("the gateway has no model")
        return d["choices"][0]["message"]["content"], d.get("x_label") or d.get("model") or "language model"
    except (OSError, http.client.HTTPException, ValueError, KeyError, IndexError, TypeError, AttributeError) as e:
        raise Unavailable(type(e).__name__) from e


def fault(raw: str, passage: str, facts: str) -> tuple[str, str]:
    """(answer, "") when the model's reply may be shown, else ("", what is wrong with it)."""
    m = re.search(r"\{.*\}", raw or "", re.S)
    try:
        d = json.loads(m[0]) if m else None
    except ValueError:
        d = None
    if not isinstance(d, dict) or not isinstance(d.get("quote"), str) or not isinstance(d.get("answer"), str):
        return "", "it was not in the agreed form"
    quote, text = " ".join(d["quote"].split()), " ".join(d["answer"].split())
    if not text:
        return "", "it was empty"
    if len(quote) < 5 or quote.lower() not in " ".join(passage.split()).lower():
        return "", "its quote is not in the document"
    allowed = set(NUMBER.findall(facts))
    said = set(NUMBER.findall(text))
    if said - allowed:
        return "", f"it said {', '.join(sorted(said - allowed))}, which the wording does not"
    if SPELLED.search(text):
        return "", "it spelled out a number, which cannot be compared"
    missing = sorted(allowed - said) + [c for c in CONDITIONS if c in facts.lower() and c not in text.lower()]
    if missing:
        return "", f"it left out: {', '.join(missing)}"
    return text, ""
