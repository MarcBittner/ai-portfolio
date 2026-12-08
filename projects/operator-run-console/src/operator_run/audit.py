"""Append-only, hash-chained action log."""

from __future__ import annotations

import hashlib
import json

GENESIS = "0" * 64


def canon(value):
    """Integral floats become ints: JSON in the browser cannot tell 89.0 from 89."""
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if isinstance(value, dict):
        return {k: canon(v) for k, v in value.items()}
    if isinstance(value, list):
        return [canon(v) for v in value]
    return value


def digest_of(body: dict) -> str:
    return hashlib.sha256(json.dumps(canon(body), sort_keys=True).encode()).hexdigest()


class Chain:
    def __init__(self) -> None:
        self.entries: list[dict] = []

    @property
    def head(self) -> str:
        return self.entries[-1]["hash"] if self.entries else GENESIS

    def add(self, actor: str, action: str, detail: dict) -> dict:
        body = {"seq": len(self.entries), "actor": actor, "action": action, "detail": detail,
                "prev": self.head}
        digest = digest_of(body)
        entry = {**body, "hash": digest}
        self.entries.append(entry)
        return entry


def verify(entries: list[dict]) -> tuple[bool, int | None]:
    prev = GENESIS
    for i, e in enumerate(entries):
        body = {k: e[k] for k in ("seq", "actor", "action", "detail", "prev")}
        digest = digest_of(body)
        if e["prev"] != prev or e["hash"] != digest or e["seq"] != i:
            return False, i
        prev = e["hash"]
    return True, None
