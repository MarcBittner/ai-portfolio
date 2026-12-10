"""DSSE-signed in-toto statements (ECDSA P-256) over an artifact digest."""

from __future__ import annotations

import base64
import hashlib
import json

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec

PAYLOAD_TYPE = "application/vnd.in-toto+json"


def canonical(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def new_key() -> ec.EllipticCurvePrivateKey:
    return ec.generate_private_key(ec.SECP256R1())


def _pae(payload: bytes) -> bytes:
    kind = PAYLOAD_TYPE.encode()
    return b"DSSEv1 %d %s %d %s" % (len(kind), kind, len(payload), payload)


def attest(key, name: str, digest: str, predicate_type: str, predicate: dict) -> dict:
    payload = canonical({
        "_type": "https://in-toto.io/Statement/v1",
        "subject": [{"name": name, "digest": {"sha256": digest}}],
        "predicateType": predicate_type,
        "predicate": predicate,
    })
    sig = key.sign(_pae(payload), ec.ECDSA(hashes.SHA256()))
    return {"payloadType": PAYLOAD_TYPE, "payload": base64.b64encode(payload).decode(),
            "signatures": [{"sig": base64.b64encode(sig).decode()}]}


def open_envelope(public_key, envelope: dict) -> dict | None:
    """The signed statement, or None if the signature does not verify."""
    payload = base64.b64decode(envelope["payload"])
    try:
        public_key.verify(base64.b64decode(envelope["signatures"][0]["sig"]), _pae(payload),
                          ec.ECDSA(hashes.SHA256()))
    except InvalidSignature:
        return None
    return json.loads(payload)
