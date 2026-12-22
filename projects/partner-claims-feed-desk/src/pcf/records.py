"""Partner formats: a pipe-delimited batch file with a control trailer, and a signed JSON event."""

from __future__ import annotations

import hashlib
import hmac
from datetime import date

SETTINGS = {"office", "inpatient", "outpatient", "emergency"}
ACTIONS = {"original": 0, "adjust": 0, "cancel": 1}
CLAIM_FIELDS = ["claim_id", "line", "version", "action", "member_id", "service_date", "setting", "paid"]


class BadRecord(ValueError):
    """The record can never succeed as sent."""


class BadFile(ValueError):
    """The whole file is held: nothing from it is queued."""


def claim(raw: dict) -> dict:
    missing = [f for f in CLAIM_FIELDS if str(raw.get(f, "")).strip() == ""]
    if missing:
        raise BadRecord("missing " + ", ".join(missing))
    if raw["action"] not in ACTIONS:
        raise BadRecord(f"unknown action {raw['action']!r}")
    if raw["setting"] not in SETTINGS:
        raise BadRecord(f"unknown care setting {raw['setting']!r}")
    try:
        line, version = int(raw["line"]), int(raw["version"])
        cents = round(float(raw["paid"]) * 100)
        date.fromisoformat(str(raw["service_date"]))
    except (ValueError, OverflowError) as e:
        raise BadRecord(f"unreadable number or date: {e}") from e
    return {"claim_id": str(raw["claim_id"]), "line": line, "version": version, "member_id": str(raw["member_id"]),
            "service_date": str(raw["service_date"]), "setting": raw["setting"], "paid_cents": cents, "cancelled": ACTIONS[raw["action"]]}


def parse_file(text: str) -> tuple[str, list[dict]]:
    lines = [ln.strip() for ln in text.strip().splitlines() if ln.strip()]
    if len(lines) < 2:
        raise BadFile("empty file")
    header = lines[0].split("|")
    if header[0] == "member_id":
        kind, want = "roster", ["member_id", "practice"]
    else:
        kind, want = "claims", CLAIM_FIELDS
    if header != want:
        raise BadFile(f"columns changed: expected {'|'.join(want)}, got {lines[0]}")
    trailer = lines[-1].split("|")
    body = lines[1:-1]
    if trailer[0] != "TRAILER" or len(trailer) != 2:
        raise BadFile("no control trailer: the transfer is truncated")
    if trailer[1] != str(len(body)):
        raise BadFile(f"trailer says {trailer[1]} records, file has {len(body)}")
    records = []
    for ln in body:
        cells = ln.split("|")
        records.append(dict(zip(want, cells, strict=True)) if len(cells) == len(want) else {"unreadable": ln})
    return kind, records


def sign(secret: str, body: bytes) -> str:
    return hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def verify(secret: str, body: bytes, signature: str) -> bool:
    return hmac.compare_digest(sign(secret, body).encode(), signature.encode())
