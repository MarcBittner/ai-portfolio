import json
import os
import re
import urllib.request

from .corpus import SECTION_ID
from .retrieval import tokens

SYSTEM = (
    "Answer the question for a compliance reviewer in at most two short sentences, using only the policy text given. "
    "End each sentence with the id of the section it came from, copied from the square brackets before that text."
)


def complete(prompt: str, visitor: str) -> tuple[str, str]:
    url = os.environ.get("LLM_GATEWAY_URL", "")
    if not url:
        raise RuntimeError("no language model is configured")
    body = {"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}], "max_tokens": 120}
    req = urllib.request.Request(
        url.rstrip("/") + "/v1/chat/completions",
        data=json.dumps(body).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
    )
    with urllib.request.urlopen(req, timeout=45) as r:
        d = json.loads(r.read())
    if d.get("x_tier") == "offline":
        raise RuntimeError("the language model is not available right now")
    return d["choices"][0]["message"]["content"].strip(), d.get("x_label", "")


def check_draft(draft: str, passages: dict[str, str]) -> list[dict]:
    """A sentence passes only if it cites a retrieved section, its numbers are in that section and most words are too."""
    out = []
    for sentence in re.split(r"(?<=[\].!?])\s+(?=[A-Z])", draft.strip()):
        cited = SECTION_ID.findall(sentence)
        claim = SECTION_ID.sub("", re.sub(r"\[[^\]]*\]", "", sentence)).strip(" .,")
        if not claim:
            continue
        source = " ".join(passages.get(c, "") for c in cited)
        words, have = tokens(claim), set(tokens(source))
        problem = ""
        if not cited:
            problem = "no section cited"
        elif any(c not in passages for c in cited):
            problem = "cites a section that was not retrieved"
        elif any(n not in have for n in words if n.isdigit()):
            problem = "states a number the cited section does not"
        elif words and sum(w in have for w in words) / len(words) < 0.6:
            problem = "mostly not in the cited section"
        out.append({"text": sentence, "supported": not problem, "problem": problem})
    return out
