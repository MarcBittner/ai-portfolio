"""The live model reads one note; each field is shown beside the rule extractor so disagreements are visible."""

from __future__ import annotations

import json
import re

from . import llm
from .notes import FIELDS, extract

SYSTEM = ('Read the insurance claim note. Reply with JSON only: {"body_part":"back|shoulder|knee|wrist|neck|other",'
          '"opioid":true|false,"surgery":true|false,"attorney":true|false}')
PARTS = {"back", "shoulder", "knee", "wrist", "neck", "other"}


def parse(reply: str) -> dict | None:
    m = re.search(r"\{.*?\}", reply, re.S)
    try:
        data = json.loads(m.group(0)) if m else None
    except ValueError:
        return None
    if not isinstance(data, dict) or data.get("body_part") not in PARTS or not all(isinstance(data.get(f), bool) for f in FIELDS[1:]):
        return None
    return {f: data[f] for f in FIELDS}


def read_note(text: str, visitor: str = "") -> dict:
    rules = extract(text)
    reply, label = llm.chat(SYSTEM, text, 60, visitor)
    model = parse(reply)
    if reply and model is None:
        label += ": reply did not match the schema"
    disagree = [f for f in FIELDS if model and model[f] != rules[f]]
    return {"rules": rules, "model": model, "label": label, "disagree": disagree, "needs_review": bool(disagree) or model is None}
