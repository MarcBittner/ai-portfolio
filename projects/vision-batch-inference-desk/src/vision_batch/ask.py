"""Plain English to a dataset view. The model proposes four fields; code checks them and builds the filter."""

from __future__ import annotations

import json
import re

from . import llm
from .dataset import CAMERAS, CLASSES, CONDITIONS

FIELDS = {"label": CLASSES, "condition": CONDITIONS, "camera": CAMERAS}
WORDS = {
    "label": {"vehicle": r"vehicle|car\b|cars\b|truck|van", "pedestrian": r"pedestrian|person|people|walker", "sign": r"\bsigns?\b"},
    "condition": {"night": r"night|dark", "fog": r"fog|haze|hazy|mist", "day": r"\bday|daylight|daytime"},
    "camera": {c: c.replace("-", "[- ]") for c in CAMERAS},
}
SYSTEM = (
    "Turn the request into JSON with keys label, condition, camera, max_confidence. "
    f"label is one of {list(CLASSES)} or null. condition is one of {list(CONDITIONS)} or null. "
    f"camera is one of {list(CAMERAS)} or null. max_confidence is a number 0-1 or null. JSON only."
)


def parse_rules(question: str) -> dict:
    q = question.lower()
    view: dict = {f: next((v for v, rx in WORDS[f].items() if re.search(rx, q)), None) for f in FIELDS}
    m = re.search(r"(?:below|under|less than)\s+(0?\.\d+|\d{1,2}\s*%)", q)
    view["max_confidence"] = None
    if m:
        raw = m.group(1)
        view["max_confidence"] = float(raw.rstrip("% ")) / 100 if "%" in raw else float(raw)
    elif re.search(r"unsure|uncertain|low.confidence", q):
        view["max_confidence"] = 0.7
    return view


def validate(text: str, rules: dict) -> tuple[dict | None, str]:
    m = re.search(r"\{.*\}", text, re.S)
    try:
        raw = json.loads(m.group(0)) if m else None
    except ValueError:
        raw = None
    if not isinstance(raw, dict):
        return None, "reply was not JSON"
    view = {}
    for field, allowed in FIELDS.items():
        value = raw.get(field)
        if value in (None, "", "null"):
            value = None
        elif value not in allowed:
            return None, f"{field} {value!r} is not in the schema"
        if value != rules[field]:
            return None, f"{field}: model said {value}, the request says {rules[field]}"
        view[field] = value
    conf = raw.get("max_confidence")
    if rules["max_confidence"] is None:
        conf = None
    elif not isinstance(conf, int | float) or abs(conf - rules["max_confidence"]) > 0.05:
        return None, "confidence threshold does not match the request"
    view["max_confidence"] = conf
    return view, ""


def to_filter(view: dict, model_key: str) -> dict:
    query: dict = {"model": model_key}
    for field in ("condition", "camera"):
        if view[field]:
            query[field] = view[field]
    if view["label"]:
        query["labels"] = view["label"]
    if view["max_confidence"] is not None:
        elem: dict = {"confidence": {"$lt": view["max_confidence"]}}
        if view["label"]:
            elem["label"] = view["label"]
        query["detections"] = {"$elemMatch": elem}
    return query


def ask(question: str, visitor: str = "") -> dict:
    rules = parse_rules(question)
    rejected = ""
    try:
        reply = llm.chat(SYSTEM, question, visitor, max_tokens=60)
    except llm.LimitReached:
        reply, rejected = None, "model rate limit reached"
    if reply is not None:
        view, rejected = validate(reply.text, rules)
        if view is not None:
            return {"view": view, "source": llm.source_label(reply), "rejected": ""}
    return {"view": rules, "source": llm.source_label(reply, used_fallback=reply is not None), "rejected": rejected}
