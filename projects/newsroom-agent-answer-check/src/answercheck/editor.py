"""The question an editor gets about a sentence. A model may word it; code decides whether to use its wording."""

import http.client
import json
import os
import re
import urllib.request

EDITOR = "Morgan Tell, city editor (made up)"


def _complete(prompt):
    url = os.environ["LLM_GATEWAY_URL"].rstrip("/")
    if not url.endswith("/chat/completions"):
        url += "/chat/completions" if url.endswith("/v1") else "/v1/chat/completions"
    body = {"model": os.environ.get("LLM_MODEL", "default"), "max_tokens": 120,
            "messages": [{"role": "user", "content": prompt}]}
    headers = {"Content-Type": "application/json"}
    if os.environ.get("LLM_GATEWAY_KEY"):
        headers["Authorization"] = f"Bearer {os.environ['LLM_GATEWAY_KEY']}"
    request = urllib.request.Request(url, json.dumps(body).encode(), headers)
    with urllib.request.urlopen(request, timeout=8) as response:
        return json.load(response)["choices"][0]["message"]["content"]


def _accept(text, given):
    """A short question that brings in no figure or capitalised word of its own."""
    if not (10 <= len(text) <= 240 and text.endswith("?") and "\n" not in text):
        return False
    known = given.lower()
    new = [w for w in re.findall(r"[A-Z][a-z]+|\d+", text[1:]) if w.lower() not in known]
    return not new


def question(sentence, why):
    rule = f"Which article or record shows this, or should it come out: \u201c{sentence}\u201d?"
    if os.environ.get("LLM_GATEWAY_URL"):
        prompt = (f"A checker could not back this sentence from our archive.\nSentence: {sentence}\nReason: {why}\n"
                  "Write the one short question an editor has to clear up. Add no new names or figures. "
                  "Reply with the question only.")
        try:
            text = _complete(prompt).strip()
            if _accept(text, f"{sentence} {why} Which Where Who What Is Are Can Does Do"):
                return {"text": text, "by": "model"}
        except (OSError, ValueError, LookupError, TypeError, AttributeError, http.client.HTTPException):
            return {"text": rule, "by": "rule"}
    return {"text": rule, "by": "rule"}
