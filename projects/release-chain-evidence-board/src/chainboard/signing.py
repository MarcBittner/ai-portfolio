"""DSSE envelopes around in-toto statements, signed with ECDSA P-256."""

import base64
import hashlib
import json

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec

PAYLOAD_TYPE = "application/vnd.in-toto+json"

# Fresh per process: the demo never holds a long-lived key.
BUILD_KEY = ec.generate_private_key(ec.SECP256R1())
LAPTOP_KEY = ec.generate_private_key(ec.SECP256R1())


def digest(value) -> str:
    raw = value if isinstance(value, bytes) else json.dumps(value, sort_keys=True).encode()
    return hashlib.sha256(raw).hexdigest()


def public_pem(key=BUILD_KEY) -> str:
    return key.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    ).decode()


def _pae(payload: bytes) -> bytes:
    return b"DSSEv1 %d %s %d %s" % (len(PAYLOAD_TYPE), PAYLOAD_TYPE.encode(), len(payload), payload)


def envelope(name: str, subject_digest: str, predicate_type: str, predicate: dict, key=BUILD_KEY) -> dict:
    statement = {
        "_type": "https://in-toto.io/Statement/v1",
        "subject": [{"name": name, "digest": {"sha256": subject_digest}}],
        "predicateType": predicate_type,
        "predicate": predicate,
    }
    payload = json.dumps(statement, sort_keys=True).encode()
    signature = key.sign(_pae(payload), ec.ECDSA(hashes.SHA256()))
    return {
        "payloadType": PAYLOAD_TYPE,
        "payload": base64.b64encode(payload).decode(),
        "signatures": [{"sig": base64.b64encode(signature).decode()}],
    }


def open_envelope(env: dict, public_key=None) -> dict | None:
    """The statement if the signature verifies against the build service key, else None."""
    public_key = public_key or BUILD_KEY.public_key()
    payload = base64.b64decode(env["payload"])
    try:
        public_key.verify(base64.b64decode(env["signatures"][0]["sig"]), _pae(payload), ec.ECDSA(hashes.SHA256()))
    except InvalidSignature:
        return None
    return json.loads(payload)
