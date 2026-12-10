"""A model proposes new wording; the same checks decide whether it can be used."""

import json
import os
import re
import urllib.error
import urllib.request

from . import reviews

SYSTEM = ("You edit financial marketing so it follows a rule. Reply with only the new sentence. "
          "Do not add any number that is not in the original.")


def _call(messages: list[dict], visitor: str) -> dict:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": messages, "max_tokens": 70, "temperature": 0}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor})
    with urllib.request.urlopen(req, timeout=85) as r:
        return json.loads(r.read())


def judge(review: dict, n: int, proposed: str) -> list[str]:
    original = review["claims"][n]["text"]
    problems = [f"still breaks {f['section']} {f['title']}" for f in reviews.check_rewrite(review, n, proposed)]
    new_numbers = set(re.findall(r"\d+(?:\.\d+)?", proposed)) - set(re.findall(r"\d+(?:\.\d+)?", original))
    if new_numbers:
        problems.append("invents a number: " + ", ".join(sorted(new_numbers)))
    return problems


def propose(review: dict, n: int, visitor: str = "") -> dict:
    claim = review["claims"][n]
    unavailable = {"available": False, "text": "", "problems": []}
    if not os.environ.get("LLM_GATEWAY_URL"):
        return {**unavailable, "note": "No model gateway is configured. Write the wording yourself."}
    rules = " ".join(f["text"] for f in claim["findings"])
    messages = [{"role": "system", "content": SYSTEM},
                {"role": "user", "content": f"Rule: {rules}\nSentence: {claim['text']}\nNew sentence:"}]
    try:
        d = _call(messages, visitor)
        text = d["choices"][0]["message"]["content"].strip().split("\n")[0].strip()
    except urllib.error.HTTPError as e:
        why = "Daily model limit reached" if e.code == 429 else f"Model gateway error {e.code}"
        return {**unavailable, "note": f"{why}. Write the wording yourself."}
    except Exception as e:  # network, timeout, bad JSON
        return {**unavailable, "note": f"Model unreachable ({type(e).__name__}). Write the wording yourself."}
    if len(text) > 1 and text[0] == text[-1] == '"':
        text = text[1:-1]
    note = f"Answered by the {d.get('x_tier', 'unknown')} tier"
    if d.get("x_label"):
        note += f" ({d['x_label']})"
    return {"available": True, "text": text, "problems": judge(review, n, text), "note": note + "."}
