"""Agent credentials. Demo keys are derived from the agent id so the registry stays stateless; a real
deployment would hold per-agent secrets in a vault."""
from __future__ import annotations

import hashlib
import hmac
import json

from .data import AGENTS

FIELDS = ("agent_id", "counterparty", "amount_cents", "currency", "memo", "ts", "nonce")


def _key(agent_id: str) -> bytes:
    return hashlib.sha256(f"demo-agent-key:{agent_id}".encode()).digest()


def canonical(intent: dict) -> bytes:
    return json.dumps({k: intent.get(k) for k in FIELDS}, sort_keys=True, separators=(",", ":")).encode()


def sign(intent: dict) -> str:
    return hmac.new(_key(intent["agent_id"]), canonical(intent), hashlib.sha256).hexdigest()


def verify(intent: dict, signature: str) -> bool:
    if intent.get("agent_id") not in AGENTS or not isinstance(signature, str):
        return False
    return hmac.compare_digest(sign(intent), signature)
