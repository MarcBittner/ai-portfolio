"""Append-only evidence records; each one carries the hash of the one before it."""

import hashlib
import json
from datetime import UTC, datetime

GENESIS = "0" * 64


def _digest(record: dict) -> str:
    body = {k: v for k, v in record.items() if k != "hash"}
    return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()


def append(chain: list[dict], control: str, result: str, subject: str, detail: str) -> dict:
    record = {
        "n": len(chain) + 1,
        "at": datetime.now(UTC).isoformat(timespec="seconds"),
        "control": control,
        "result": result,
        "subject": subject,
        "detail": detail,
        "previous": chain[-1]["hash"] if chain else GENESIS,
    }
    record["hash"] = _digest(record)
    chain.append(record)
    return record


def verify(chain: list[dict]) -> int | None:
    """Number of the first altered record, or None when the chain is intact."""
    previous = GENESIS
    for record in chain:
        if record["previous"] != previous or record["hash"] != _digest(record):
            return record["n"]
        previous = record["hash"]
    return None
