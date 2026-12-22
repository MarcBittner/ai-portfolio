"""Hash-chained, Ed25519-signed audit records, and the offline check an assessor runs on an export."""

import base64
import hashlib
import json
import sys

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey

from admission.policy import Grant, decide

GENESIS = "0" * 64


def _canon(record: dict) -> bytes:
    return json.dumps({k: v for k, v in record.items() if k not in ("hash", "signature")}, sort_keys=True, separators=(",", ":")).encode()


class Ledger:
    def __init__(self) -> None:
        self._key = Ed25519PrivateKey.generate()
        self.records: list[dict] = []

    @property
    def public_key(self) -> str:
        raw = self._key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
        return base64.b64encode(raw).decode()

    def add(self, **fields) -> dict:
        record = {"seq": len(self.records) + 1, "prev": self.records[-1]["hash"] if self.records else GENESIS, **fields}
        digest = hashlib.sha256(_canon(record))
        record["hash"] = digest.hexdigest()
        record["signature"] = base64.b64encode(self._key.sign(digest.digest())).decode()
        self.records.append(record)
        return record

    def export(self) -> dict:
        return {"public_key": self.public_key, "records": [dict(r) for r in self.records]}


def fingerprint(public_key: str) -> str:
    return hashlib.sha256(base64.b64decode(public_key)).hexdigest()[:16]


def verify(export: dict) -> dict:
    """Check the chain and signatures, then re-decide every executed action against the grant it ran under."""
    key = Ed25519PublicKey.from_public_bytes(base64.b64decode(export["public_key"]))
    prev, approved, executed, grant, spent = GENESIS, set(), 0, None, 0.0

    def fail(seq: int, why: str) -> dict:
        return {"ok": False, "record": seq, "reason": why, "key": fingerprint(export["public_key"])}

    for n, record in enumerate(export["records"], 1):
        digest = hashlib.sha256(_canon(record))
        if record["seq"] != n or record["prev"] != prev:
            return fail(n, "a record is missing or out of order")
        if record["hash"] != digest.hexdigest():
            return fail(n, "the record was changed after it was written")
        try:
            key.verify(base64.b64decode(record["signature"]), digest.digest())
        except InvalidSignature:
            return fail(n, "the signature does not match")
        prev = record["hash"]
        event = record["event"]
        if event == "run_started":
            grant, spent = Grant.from_dict(record["grant"]), 0.0
        elif event == "approved":
            approved.add(record["action"])
        elif event == "executed":
            verdict, _ = decide(grant, record["tool"], record["target"], spent, record["cost"])
            if verdict == "deny" or (verdict == "approve" and record["action"] not in approved):
                return fail(n, "an action ran that the grant did not allow")
            spent += record["cost"]
            executed += 1
    return {"ok": True, "records": len(export["records"]), "executed_actions": executed, "key": fingerprint(export["public_key"])}


if __name__ == "__main__":
    with open(sys.argv[1]) as fh:
        result = verify(json.load(fh))
    print(json.dumps(result))
    sys.exit(0 if result["ok"] else 1)
