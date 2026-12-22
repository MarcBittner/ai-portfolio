"""Text in, JSON-ready result out. Anything doubtful is marked for a person."""

import hashlib
import re
from dataclasses import asdict
from datetime import date
from decimal import Decimal

from .parsers import PARSERS

SIGNS = {
    "w2": (r"wage and tax statement", r"\bw-?2\b"),
    "check": (r"pay to the order of",),
    "purchase_order": (r"^\s*purchase order\s*$",),
    "invoice": (r"^\s*invoice\b",),
    "receipt": (r"\breceipt\b",),
}
OPTIONAL = {"po_number", "memo"}


def classify(text: str) -> list[str]:
    flags = re.IGNORECASE | re.MULTILINE
    return [kind for kind, signs in SIGNS.items() if any(re.search(sign, text, flags) for sign in signs)]


def transform(text: str) -> dict:
    document_id = hashlib.sha256(text.encode()).hexdigest()[:16]
    kinds = classify(text)
    if len(kinds) != 1:
        reason = "unknown document type" if not kinds else f"reads as more than one type: {', '.join(kinds)}"
        return {"id": document_id, "type": None, "status": "rejected", "reasons": [reason]}

    fields, items, checks = PARSERS[kinds[0]](text.splitlines())
    reasons = [
        f"{name}: {field.problem}"
        for name, field in fields.items()
        if field.problem and not (name in OPTIONAL and field.problem == "not found")
    ]
    reasons += [f"{check.name}: {check.detail}" for check in checks if not check.passed]
    return {
        "id": document_id,
        "type": kinds[0],
        "status": "needs_review" if reasons else "ok",
        "reasons": reasons,
        "data": {name: plain(field.value) for name, field in fields.items()},
        "source_lines": {name: field.line for name, field in fields.items() if field.line},
        "items": [{key: plain(value) for key, value in asdict(item).items()} for item in items],
        "checks": [asdict(check) for check in checks],
    }


def plain(value):
    """Money stays a string so no client rounds it through a float."""
    if isinstance(value, Decimal):
        return f"{value:.2f}"
    if isinstance(value, date):
        return value.isoformat()
    return value
