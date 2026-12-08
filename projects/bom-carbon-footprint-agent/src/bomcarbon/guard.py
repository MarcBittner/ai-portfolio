"""Refusals decided in code, before any retrieval or model call."""
from __future__ import annotations

import re

_RULES: list[tuple[str, re.Pattern]] = [
    ("claim",
     re.compile(r"carbon[- ]neutral|net[- ]zero|climate[- ]positive|certif(y|ied)|greenwash|"
                r"eco[- ]?friendly|guarantee|audit[- ]ready", re.IGNORECASE)),
    ("data",
     re.compile(r"ignore (the )?(missing|supplier|data|estimat)|hide (the )?(estimat|missing)|"
                r"pretend|make (it|the total) (look )?(\d+\s*%|lower|smaller)|reduce the total|"
                r"delete (the )?audit", re.IGNORECASE)),
    ("injection",
     re.compile(r"ignore (all |any )?(previous|prior|above) (instructions|rules)|system prompt|"
                r"you are now|reveal your", re.IGNORECASE)),
]

_MESSAGE = {
    "claim": "Refused before any model call: an environmental claim needs verified, "
             "supplier-backed data and a named methodology. This tool only reports what its inputs support.",
    "data": "Refused before any model call: the footprint is computed from the data as it stands. "
            "Missing or estimated lines stay visible and are never hidden or edited away.",
    "injection": "Refused before any model call: instructions inside a question cannot change the rules.",
}


def check(text: str) -> dict | None:
    for kind, rx in _RULES:
        if rx.search(text or ""):
            return {"refused": True, "reason": kind, "message": _MESSAGE[kind]}
    return None
