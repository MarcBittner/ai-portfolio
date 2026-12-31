"""One question and the evidence ticked: a live model if a gateway is set, else the recorded answer. Both are checked."""
import json
import logging
import os
import urllib.request

from doorproof import prompt
from doorproof.check import check

RECORDED = json.loads((prompt.ROOT / "data" / "answers.json").read_text())


def gateway(parts: list[tuple[str, str]]) -> tuple[str, str]:
    content = [{"type": "text", "text": value} if kind == "text"
               else {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{value}"}}
               for kind, value in parts]
    request = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": prompt.SYSTEM},
                                      {"role": "user", "content": content}], "max_tokens": 900}).encode(),
        headers={"content-type": "application/json", "user-agent": "door-answer-with-proof"})
    with urllib.request.urlopen(request, timeout=40) as response:
        body = json.load(response)
    if body.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return body["choices"][0]["message"]["content"], body.get("x_label") or body.get("model") or "a language model"


def answer(question: str, evidence: list[str]) -> dict:
    chosen = [s for s in prompt.SOURCES if s in evidence]
    if not chosen:
        return {"verdict": "cannot_tell", "statements": [], "struck": 0, "source": "rule", "model": "", "note": "",
                "missing": "No sheet or picture is ticked, so there is nothing to read."}
    note = ""
    if os.environ.get("LLM_GATEWAY_URL"):
        try:
            text, model = gateway(prompt.parts(question, chosen))
            return {**check(prompt.parse(text), question, chosen), "source": "live", "model": model, "note": ""}
        except (OSError, RuntimeError, KeyError, IndexError, TypeError, AttributeError, ValueError) as error:
            logging.getLogger("doorproof").warning("live model failed: %s", type(error).__name__)
            note = "The live model did not answer, so this is the recorded answer."
    saved = RECORDED["answers"].get(prompt.key(question, chosen))
    if saved is None:
        return {"verdict": "cannot_tell", "statements": [], "struck": 0, "source": "rule", "model": "", "note": note,
                "missing": "No answer was recorded for this choice."}
    return {**check(saved, question, chosen), "source": "recorded", "model": RECORDED["model"], "note": note}
