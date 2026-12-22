"""Optional rewording of a reply. The facts come from code; a rewrite that changes one is thrown away."""
import json
import os
import urllib.request

from . import rules

SYSTEM = ("Rewrite this text message from a dog groomer to a client so it sounds warm and brief. Keep every day, "
          "date, time and price exactly as written. Add no new facts. Reply with the message only.")


def gateway(draft: str) -> str:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": draft}],
                         "max_tokens": 160}).encode(),
        headers={"content-type": "application/json", "user-agent": "solo-pro-booking-desk"})
    with urllib.request.urlopen(req, timeout=25) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"].strip()


def reword(draft: str, chat=gateway) -> dict:
    note = "No model is connected. This is the built-in wording."
    if chat is not gateway or os.environ.get("LLM_GATEWAY_URL"):
        try:
            text = chat(draft)
            problem = rules.reword_problem(text, draft)
            if not problem:
                return {"text": text, "note": "Reworded by a language model. Times and prices checked."}
            note = f"The model's rewrite {problem}, so the built-in wording is kept."
        except (OSError, RuntimeError, KeyError, ValueError):
            note = "The model did not answer. This is the built-in wording."
    return {"text": draft, "note": note}
