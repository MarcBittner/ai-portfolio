"""Interprets an app manifest. The agent edits data, never executable code, so any proposal is safe to run."""
from __future__ import annotations

import hashlib
import hmac
from typing import Any

SECRETS = {"current": b"demo-secret-new", "previous": b"demo-secret-old"}


def lookup(event: Any, path: str) -> Any:
    for part in path.split("."):
        if isinstance(event, dict):
            event = event.get(part)
        elif isinstance(event, list) and part.isdigit() and int(part) < len(event):
            event = event[int(part)]
        else:
            return None
    return event


def leaves(event: Any, prefix: str = "") -> dict[str, Any]:
    items = event.items() if isinstance(event, dict) else enumerate(event) if isinstance(event, list) else None
    if items is None:
        return {prefix: event}
    out: dict[str, Any] = {}
    for k, v in items:
        out.update(leaves(v, f"{prefix}.{k}" if prefix else str(k)))
    return out


def transform(manifest: dict[str, Any], event: dict[str, Any]) -> dict[str, str] | None:
    when = manifest.get("when")
    if when and lookup(event, when["path"]) != when["equals"]:
        return None
    out = {k: str(v) for k, path in manifest["map"].items() if (v := lookup(event, path)) not in (None, "")}
    return out if "email" in out else None


def sign(secret: str, body: bytes) -> str:
    return hmac.new(SECRETS[secret], body, hashlib.sha256).hexdigest()


def accepts(manifest: dict[str, Any], body: bytes, signature: str) -> bool:
    if not manifest["verify_signature"]:
        return True
    return any(hmac.compare_digest(sign(s, body), signature) for s in manifest["secrets"] if s in SECRETS)


def writes(manifest: dict[str, Any], events: list[dict[str, Any]]) -> int:
    seen, n = set(), 0
    for e in events:
        key = lookup(e, manifest["dedupe_key"])
        if key is not None and key in seen:
            continue
        seen.add(key)
        n += transform(manifest, e) is not None
    return n


def calls_per_event(manifest: dict[str, Any]) -> int:
    lookup_calls = 0 if manifest["cache_lookups"] else 1
    write_calls = 1 if manifest["batch_writes"] else max(len(manifest["map"]), 1)
    return lookup_calls + write_calls
