"""One checked path to a model: policy check, identifier redaction, hash-chained log. No provider is called."""

import hashlib
import json
import re
from datetime import UTC, datetime

from . import catalog

IDENTIFIERS = {
    "email": r"[\w.+-]+@[\w-]+\.\w+",
    "phone": r"\b\d{3}[-.]\d{3}[-.]\d{4}\b",
    "ssn": r"\b\d{3}-\d{2}-\d{4}\b",
    "mrn": r"\bMRN[-: ]?\d{5,}\b",
    "date of birth": r"\bDOB[: ]+\d{1,2}/\d{1,2}/\d{4}\b",
}
GENESIS = "0" * 64


def redact(text: str) -> tuple[str, list[str]]:
    removed = []
    for label, pattern in IDENTIFIERS.items():
        text, count = re.subn(pattern, f"[{label} removed]", text)
        removed += [label] * count
    return text, removed


def _digest(record: dict) -> str:
    return hashlib.sha256(json.dumps(record, sort_keys=True).encode()).hexdigest()


def call(log: list[dict], entries, service: str, provider: str, model: str, data_class: str, features: list[str], text: str) -> dict:
    reasons = catalog.check(entries, provider, model, data_class, features)
    sent, removed = redact(text) if data_class == "PHI" else (text, [])
    record = {
        "at": datetime.now(UTC).isoformat(timespec="seconds"),
        "service": service,
        "provider": provider,
        "model": model,
        "data_class": data_class,
        "decision": "refused" if reasons else "allowed",
        "reasons": reasons,
        "identifiers_removed": len(removed),
        "text_sha256": hashlib.sha256(sent.encode()).hexdigest(),
        "previous": log[-1]["hash"] if log else GENESIS,
    }
    record["hash"] = _digest(record)
    log.append(record)
    return {**record, "would_send": None if reasons else sent}


def verify(log: list[dict]) -> bool:
    previous = GENESIS
    for record in log:
        body = {k: v for k, v in record.items() if k != "hash"}
        if body["previous"] != previous or _digest(body) != record["hash"]:
            return False
        previous = record["hash"]
    return True
