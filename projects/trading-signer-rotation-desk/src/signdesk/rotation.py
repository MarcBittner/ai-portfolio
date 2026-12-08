"""Two rotations that fail differently.

A signing key is an on-chain identity: it cannot be swapped in place, so the new signer is
added to the vault's signer set, probed, made current, and only then is the old one removed.
An API secret follows the four Secrets Manager steps with staging labels, and a failed test
leaves the current version untouched.
"""
from __future__ import annotations

import hashlib
import secrets

from signdesk.audit import AuditLog
from signdesk.signer import Key, Signer

PROBE = b"rotation-probe"


class ApiSecret:
    def __init__(self, audit: AuditLog) -> None:
        self.audit = audit
        self.versions = {"AWSCURRENT": secrets.token_hex(16), "AWSPENDING": None, "AWSPREVIOUS": None}
        self.upstream = {self.versions["AWSCURRENT"]}

    def authenticates(self, value: str | None) -> bool:
        return value in self.upstream

    def view(self) -> dict:
        return {label: None if v is None else hashlib.sha256(v.encode()).hexdigest()[:10] for label, v in self.versions.items()}

    def rotate(self, fail_test: bool = False) -> list[dict]:
        steps = []

        def step(name: str, ok: bool, note: str) -> None:
            steps.append({"step": name, "ok": ok, "note": note, "client_ok": self.authenticates(self.versions["AWSCURRENT"])})
            self.audit.add("secret_rotation", step=name, ok=ok)

        pending = secrets.token_hex(16)
        self.versions["AWSPENDING"] = pending
        step("createSecret", True, "new version stored as AWSPENDING")
        if not fail_test:
            self.upstream.add(pending)
        step("setSecret", True, "upstream told about the new credential; the old one still works")
        if not self.authenticates(pending):
            self.versions["AWSPENDING"] = None
            step("testSecret", False, "upstream rejected the new credential; stopped, AWSCURRENT unchanged")
            return steps
        step("testSecret", True, "new credential authenticates")
        previous = self.versions["AWSCURRENT"]
        self.upstream = {pending, previous}
        self.versions = {"AWSCURRENT": pending, "AWSPENDING": None, "AWSPREVIOUS": previous}
        step("finishSecret", True, "AWSCURRENT moved; previous version kept for the overlap window")
        return steps


def rotate_key(signer: Signer, fail_probe: bool = False) -> list[dict]:
    steps = []
    old = signer.current()
    inflight = old.sign(PROBE)

    def step(name: str, ok: bool, note: str) -> None:
        steps.append({"step": name, "ok": ok, "note": note, "inflight_accepted": signer.accepts(inflight, PROBE) is not None})
        signer.audit.add("key_rotation", step=name, ok=ok)

    new = Key(max(k.version for k in signer.keys) + 1)
    new.state = "pending"
    signer.keys.append(new)
    step("create", True, f"key v{new.version} created ({new.fingerprint}), not yet trusted")
    new.state = "retiring"  # trusted by the vault, not yet used for signing
    step("add-signer", True, f"vault now accepts v{old.version} and v{new.version}")
    if fail_probe or signer.accepts(new.sign(PROBE), PROBE) != new.version:
        new.state = "disabled"
        step("probe", False, f"test signature with v{new.version} failed; v{new.version} removed, v{old.version} stays current")
        return steps
    step("probe", True, f"vault accepts a test signature from v{new.version}")
    old.state = "retiring"
    new.state = "active"
    step("promote", True, f"v{new.version} signs from now; v{old.version} signatures in flight still settle")
    return steps


def retire_old(signer: Signer) -> list[int]:
    gone = [k.version for k in signer.keys if k.state == "retiring"]
    for k in signer.keys:
        if k.state == "retiring":
            k.state = "disabled"
    signer.audit.add("key_retired", versions=gone)
    return gone


def revoke_current(signer: Signer) -> dict:
    """Compromise path: no overlap, because the overlap is exactly what an attacker would use."""
    old = signer.current()
    probe = old.sign(PROBE)
    old.state = "revoked"
    new = Key(max(k.version for k in signer.keys) + 1)
    signer.keys.append(new)
    signer.audit.add("key_revoked", revoked=old.version, replacement=new.version)
    return {"revoked": old.version, "replacement": new.version, "old_signature_accepted": signer.accepts(probe, PROBE) is not None}
