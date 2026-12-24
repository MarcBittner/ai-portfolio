"""AES-256-GCM sealing of a session record between the device and the cloud."""
import json
import os

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

# One key per process, standing in for a per-device key held in a key manager.
_KEY = AESGCM.generate_key(bit_length=256)


def seal(record: dict, context: str) -> tuple[bytes, bytes]:
    nonce = os.urandom(12)
    return nonce, AESGCM(_KEY).encrypt(nonce, json.dumps(record).encode(), context.encode())


def unseal(nonce: bytes, ciphertext: bytes, context: str) -> dict | None:
    try:
        return json.loads(AESGCM(_KEY).decrypt(nonce, ciphertext, context.encode()))
    except InvalidTag:
        return None
