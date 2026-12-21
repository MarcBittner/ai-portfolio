"""Append-only, hash-chained audit log: every state change writes one event linked to the previous hash."""

import hashlib
import json

from .models import AuditEvent

GENESIS = "0" * 64


def _digest(prev_hash: str, kind: str, detail: dict) -> str:
    body = json.dumps({"kind": kind, "detail": detail}, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(f"{prev_hash}|{body}".encode()).hexdigest()


def record(kind: str, detail: dict) -> AuditEvent:
    last = AuditEvent.objects.order_by("-id").first()
    prev_hash = last.hash if last else GENESIS
    detail = detail or {}
    return AuditEvent.objects.create(
        kind=kind,
        detail=detail,
        prev_hash=prev_hash,
        hash=_digest(prev_hash, kind, detail),
    )


def verify() -> dict:
    prev_hash = GENESIS
    events = list(AuditEvent.objects.order_by("id"))
    for event in events:
        expected = _digest(prev_hash, event.kind, event.detail)
        if event.prev_hash != prev_hash or event.hash != expected:
            return {"ok": False, "events": len(events), "broken_at": event.id}
        prev_hash = event.hash
    return {"ok": True, "events": len(events), "broken_at": None}


def serialize(event: AuditEvent) -> dict:
    return {
        "id": event.id,
        "kind": event.kind,
        "detail": event.detail,
        "prev_hash": event.prev_hash,
        "hash": event.hash,
        "created_at": event.created_at.isoformat(),
    }
