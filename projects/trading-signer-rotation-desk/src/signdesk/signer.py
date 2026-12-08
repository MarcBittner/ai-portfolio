"""Withdrawal signing behind a policy gate. Keys are generated in memory; in AWS the
private half would stay inside KMS and `Signer._sign` would be a kms:Sign call."""
from __future__ import annotations

import json

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec

from signdesk.audit import AuditLog

CHAIN_ID = 84532  # a public test network id; nothing is ever broadcast
LIMIT_SINGLE = 10_000
LIMIT_APPROVAL = 100_000
LIMIT_HOURLY = 150_000
APPROVALS_NEEDED = 2
APPROVERS = ("ops-lead", "security-oncall", "treasury")
ALLOWLIST = {"0xA11CE": "cold storage", "0xB0B5": "exchange settlement", "0xCAFE": "market maker"}


class Refused(Exception):
    def __init__(self, code: str, reason: str) -> None:
        super().__init__(reason)
        self.code, self.reason = code, reason


def payload(req: dict) -> bytes:
    return json.dumps({k: req[k] for k in ("to", "amount_usd", "chain_id", "nonce")}, sort_keys=True).encode()


class Key:
    def __init__(self, version: int) -> None:
        self.version = version
        self.state = "active"  # active | pending | retiring | disabled | revoked
        self._private = ec.generate_private_key(ec.SECP256K1())

    @property
    def fingerprint(self) -> str:
        raw = self._private.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.CompressedPoint)
        return raw.hex()[:16]

    def sign(self, data: bytes) -> bytes:
        return self._private.sign(data, ec.ECDSA(hashes.SHA256()))

    def verify(self, signature: bytes, data: bytes) -> bool:
        try:
            self._private.public_key().verify(signature, data, ec.ECDSA(hashes.SHA256()))
        except InvalidSignature:
            return False
        return True


class Signer:
    def __init__(self, audit: AuditLog) -> None:
        self.audit = audit
        self.keys = [Key(1)]
        self.used_nonces: set[int] = set()
        self.spent_hour = 0
        self.frozen = False
        self.next_nonce = 1

    def current(self) -> Key:
        for k in reversed(self.keys):
            if k.state == "active":
                return k
        raise Refused("no_key", "no active signing key")

    def check(self, req: dict, approvals: list[str]) -> None:
        if self.frozen:
            raise Refused("frozen", "signing is frozen by an incident action")
        if req["chain_id"] != CHAIN_ID:
            raise Refused("wrong_chain", f"chain id {req['chain_id']} is not {CHAIN_ID}; a signature must not replay on another chain")
        if req["nonce"] in self.used_nonces:
            raise Refused("replay", f"nonce {req['nonce']} was already signed")
        if req["to"] not in ALLOWLIST:
            raise Refused("not_allowlisted", f"{req['to']} is not on the withdrawal allowlist")
        amount = req["amount_usd"]
        if amount <= 0:
            raise Refused("bad_amount", "amount must be positive")
        if amount > LIMIT_APPROVAL:
            raise Refused("over_limit", f"${amount:,} is above the ${LIMIT_APPROVAL:,} hard limit")
        if self.spent_hour + amount > LIMIT_HOURLY:
            raise Refused("velocity", f"would take the hour to ${self.spent_hour + amount:,}, over ${LIMIT_HOURLY:,}")
        named = {a for a in approvals if a in APPROVERS}
        if amount > LIMIT_SINGLE and len(named) < APPROVALS_NEEDED:
            raise Refused("needs_approval", f"above ${LIMIT_SINGLE:,} needs {APPROVALS_NEEDED} different approvers, got {len(named)}")

    def sign(self, req: dict, approvals: list[str] | None = None) -> dict:
        approvals = approvals or []
        try:
            self.check(req, approvals)
        except Refused as e:
            self.audit.add("sign_refused", code=e.code, to=req["to"], amount_usd=req["amount_usd"], nonce=req["nonce"])
            raise
        key = self.current()
        data = payload(req)
        signature = key.sign(data)
        self.used_nonces.add(req["nonce"])
        self.next_nonce = max(self.next_nonce, req["nonce"] + 1)
        self.spent_hour += req["amount_usd"]
        self.audit.add("signed", to=req["to"], amount_usd=req["amount_usd"], nonce=req["nonce"], key_version=key.version,
                       approvals=sorted(set(approvals)))
        return {"signature": signature.hex(), "key_version": key.version, "verified": self.accepts(signature, data) == key.version}

    def accepts(self, signature: bytes, data: bytes) -> int | None:
        """What the vault does: accept any signer still in its set, return that key version."""
        for k in self.keys:
            if k.state in ("active", "retiring") and k.verify(signature, data):
                return k.version
        return None
