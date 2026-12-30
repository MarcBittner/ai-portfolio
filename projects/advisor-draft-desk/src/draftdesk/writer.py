"""The writer. A live model when one answers, else the scripted draft, always labelled."""

import json
import os
import re
import urllib.request

from .data import ADVISORS, DRAFTS, PHOTOS, SECTIONS

SYSTEM = ("You write a short web page for an independent travel advisor. Use only the facts in the record. "
          "Answer with one JSON object with the string keys headline, about, trips, reviews, footer, each a plain string. "
          "Quote a price as '<trip name> from $N per person'. Quote reviews word for word, one per line, in quotes. "
          "Put the registration number in the footer. Never name a client. Under 140 words in all.")


def gateway(prompt: str, visitor: str) -> tuple[str, str]:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}],
                         "max_tokens": 500}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor, "user-agent": "advisor-draft-desk"})
    with urllib.request.urlopen(req, timeout=40) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"], d.get("x_label") or d.get("x_tier") or "language model"


def plain(value) -> str:
    """Small models answer with lists or objects where a string was asked for."""
    if isinstance(value, dict):
        return max((plain(v) for v in value.values()), key=len, default="")
    if isinstance(value, list):
        return "\n".join(plain(v) for v in value)
    return str(value).strip()


def live(advisor: str, visitor: str = "", chat=gateway) -> tuple[dict, str, str]:
    """(draft, source, note)"""
    scripted = DRAFTS["A"][advisor]
    if chat is gateway and not os.environ.get("LLM_GATEWAY_URL"):
        return scripted, "Scripted draft", "No live model is connected here."
    record = {k: v for k, v in ADVISORS[advisor].items() if k != "clients"}
    try:
        text, label = chat(json.dumps(record), visitor)
        got = json.loads(re.search(r"\{.*\}", text, re.DOTALL).group())
        draft = {s: plain(got[s])[:1500] for s in SECTIONS if s != "photos"}
    except (OSError, RuntimeError, KeyError, ValueError, AttributeError, TypeError):
        return scripted, "Scripted draft", "The live model did not answer in a usable form."
    return {**draft, "photos": PHOTOS[advisor]}, f"Written now by {label}", ""
