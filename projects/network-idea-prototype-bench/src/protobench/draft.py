"""Business need in, typed spec out: the model first, built-in phrase rules when it cannot."""

from __future__ import annotations

import json
import re

from pydantic import ValidationError

from . import llm
from .spec import SEGMENTS, Spec

SYSTEM = """Turn a network product request into one JSON object. Reply with JSON only.
Keys: title (short), filters (1 to 4 of {"field","op","value"}), sort_by, descending, volume_tb.
Fields: segment (op eq; "enterprise", "government" or "community"), link_gbps, free_gbps,
transfer_hours (hours to move volume_tb), cloud_latency_ms (round trip), has_single_point (op eq; true when
one conduit cut isolates the site), encrypted (op eq; true or false). Number ops: gt, gte, lt, lte.
sort_by: id, link_gbps, free_gbps, transfer_hours or cloud_latency_ms.
Example request: Which community circuits need more than 12 hours to move 5 TB?
Example reply: {"title":"Slow community transfers","filters":[{"field":"segment","op":"eq","value":"community"},
{"field":"transfer_hours","op":"gt","value":12}],"sort_by":"transfer_hours","descending":true,"volume_tb":5}
Use only filters the request asks for."""


def _number(pattern: str, text: str) -> float | None:
    m = re.search(pattern, text)
    return float(m.group(1)) if m else None


def by_rules(need: str) -> Spec | None:
    text = need.lower()
    filters: list[dict] = []
    sort_by, descending = "id", False
    volume = _number(r"(\d+(?:\.\d+)?)\s*tb", text)
    for segment in SEGMENTS:
        if segment in text:
            filters.append({"field": "segment", "op": "eq", "value": segment})
            break
    hours = _number(r"(\d+(?:\.\d+)?)[\s-]*hour", text)
    if volume and hours:
        filters.append({"field": "transfer_hours", "op": "gt", "value": hours})
        sort_by, descending = "transfer_hours", True
    ms = _number(r"(\d+(?:\.\d+)?)\s*(?:ms|millisecond)", text)
    if ms is not None:
        op = "lt" if re.search(r"under|below|less than|within", text) else "gt"
        filters.append({"field": "cloud_latency_ms", "op": op, "value": ms})
        sort_by, descending = "cloud_latency_ms", True
    if re.search(r"cut|single point|diverse|diversity|redundan", text):
        filters.append({"field": "has_single_point", "op": "eq", "value": True})
    if "encrypt" in text:
        encrypted = not re.search(r"not encrypted|unencrypted|without encryption|no encryption|lack", text)
        filters.append({"field": "encrypted", "op": "eq", "value": encrypted})
    if not any(f["field"] != "segment" for f in filters):
        return None
    title = need.strip().rstrip("?.")[:90]
    return Spec(title=title, filters=filters, sort_by=sort_by, descending=descending, volume_tb=volume or 20)


def parse_reply(text: str) -> Spec:
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("no JSON in the reply")
    return Spec.model_validate(json.loads(text[start:end + 1]))


def draft(need: str, use_model: bool = True, visitor: str = "") -> dict:
    why = "You asked for the built-in rules."
    if use_model:
        try:
            reply = llm.chat(SYSTEM, f"Request: {need}", visitor=visitor, max_tokens=220)
            return {"spec": parse_reply(reply["text"]), "drafted_by": reply["model"] or reply["tier"],
                    "note": reply["label"]}
        except llm.GatewayUnavailable:
            why = "The model did not answer."
        except (ValueError, ValidationError):
            why = "The model's draft was rejected by the field allow-list."
    try:
        spec = by_rules(need)
    except ValidationError:
        spec = None
    return {"spec": spec, "drafted_by": "built-in rules", "note": why}
