"""The step that writes the answer: a live gateway, a recorded Claude answer, or a plain rule."""

import hashlib
import json
import os
import time
import urllib.request
from pathlib import Path

from .index import words

RECORDED = Path(__file__).with_name("recorded.json")
UNKNOWN = "Not in the extracts I have."

PROMPT = """You are the repair assistant of a packing line. A technician asks a question.
Answer from the manual extracts below and from nothing else.
- At most 80 words, plain text, no markdown.
- Keep numbers, units and part numbers exactly as written.
- If the extracts carry a WARNING for this job, repeat it first.
- Add no advice, warning or step that is not in the extracts.
- If the extracts do not answer the question, reply exactly: Not in the extracts I have.
- End with the page you used, like (p. 12).

MANUAL EXTRACTS
{extracts}

QUESTION: {question}"""


def prompt(question, chunks):
    return PROMPT.format(extracts="\n---\n".join(c["text"] for c in chunks), question=question)


def key(text):
    return hashlib.sha256(text.encode()).hexdigest()[:20]


def recorded():
    if not RECORDED.exists():
        return {"model": "", "answers": {}}
    return json.loads(RECORDED.read_text())


def source():
    """Which of the answer sources a build made now would use."""
    return "gateway" if os.environ.get("LLM_GATEWAY_URL") else "recorded"


def by_rule(question, chunks):
    """Copies the warnings and the best matching lines of the first passage."""
    if not chunks:
        return UNKNOWN
    asked = set(words(question))
    lines = [x for x in chunks[0]["text"].split("\n") if x and not x.startswith("[p.")]
    warnings = [x for x in lines if x.startswith("WARNING")]
    rest = sorted((x for x in lines if x not in warnings), key=lambda x: -len(asked & set(words(x))))[:3]
    return " ".join([*warnings, *(x for x in lines if x in rest), f"(p. {chunks[0]['pages'][0]})"])


def gateway(text, timeout):
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "user", "content": text}], "max_tokens": 300,
                         "temperature": 0}).encode(),
        headers={"content-type": "application/json", "user-agent": "manual-edition-signoff"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"].strip(), d.get("x_label") or d.get("model") or "gateway model"


def answer(question, chunks, deadline=None):
    """Returns the text, who wrote it, and whether the model that was meant to answer failed."""
    text = prompt(question, chunks)
    if source() == "gateway":
        # A build must finish, so late questions get no time and count as failed.
        left = 8 if deadline is None else min(8, deadline - time.monotonic())
        try:
            if left <= 0.5:
                raise RuntimeError("out of time")
            reply, model = gateway(text, left)
            if reply:
                return {"text": reply, "by": f"live answer of {model}", "failed": False}
        except (OSError, RuntimeError, KeyError, IndexError, ValueError, AttributeError, TypeError):
            pass
        return {"text": by_rule(question, chunks), "by": "rule-based answer, the live model did not reply",
                "failed": True}
    saved = recorded()
    hit = saved["answers"].get(key(text))
    if hit:
        return {"text": hit["answer"], "by": f"recorded answer of {saved['model']}", "failed": False}
    return {"text": by_rule(question, chunks), "by": "rule-based answer, no model", "failed": False}
