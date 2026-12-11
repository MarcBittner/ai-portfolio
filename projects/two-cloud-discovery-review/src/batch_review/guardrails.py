"""Output validation. A reply is accepted only if it parses, uses a known label, and quotes the source."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

from .corpus import LABELS


@dataclass
class Verdict:
    ok: bool
    reason: str = ""
    label: str = ""
    quote: str = ""
    confidence: float = 0.0


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip().lower()


def parse(raw: str) -> dict | None:
    m = re.search(r"\{.*\}", raw, re.S)
    if not m:
        return None
    try:
        d = json.loads(m.group(0))
    except json.JSONDecodeError:
        return None
    return d if isinstance(d, dict) else None


def validate(raw: str, source: str) -> Verdict:
    d = parse(raw)
    if d is None:
        return Verdict(False, "malformed_json")
    label = str(d.get("label", "")).strip().lower()
    if label not in LABELS:
        return Verdict(False, "label_not_in_schema")
    quote = str(d.get("quote", "")).strip()
    if label != "not_responsive" and (not quote or _norm(quote) not in _norm(source)):
        return Verdict(False, "quote_not_in_source")
    try:
        conf = float(d.get("confidence", 0.7))
    except (TypeError, ValueError):
        return Verdict(False, "bad_confidence")
    if not 0 <= conf <= 1:
        return Verdict(False, "bad_confidence")
    return Verdict(True, "", label, quote, conf)


def lenient(raw: str) -> Verdict:
    """What a pipeline without guardrails does: take whatever label is in the reply, else a default."""
    d = parse(raw) or {}
    label = str(d.get("label", "")).strip().lower()
    return Verdict(True, "", label if label in LABELS else "not_responsive", str(d.get("quote", "")), 0.9)
