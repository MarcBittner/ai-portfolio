import base64
import json
from dataclasses import dataclass

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa


def b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _int_b64(n: int) -> str:
    return b64(n.to_bytes((n.bit_length() + 7) // 8, "big"))


@dataclass
class Key:
    kid: str
    private: rsa.RSAPrivateKey
    retired: bool = False

    def jwk(self) -> dict:
        nums = self.private.public_key().public_numbers()
        return {"kty": "RSA", "use": "sig", "alg": "RS256", "kid": self.kid,
                "n": _int_b64(nums.n), "e": _int_b64(nums.e)}


def new_key(kid: str) -> Key:
    return Key(kid, rsa.generate_private_key(public_exponent=65537, key_size=2048))


def sign(key: Key, claims: dict) -> str:
    header = {"alg": "RS256", "typ": "JWT", "kid": key.kid}
    signing_input = f"{b64(json.dumps(header).encode())}.{b64(json.dumps(claims).encode())}"
    sig = key.private.sign(signing_input.encode(), padding.PKCS1v15(), hashes.SHA256())
    return f"{signing_input}.{b64(sig)}"


class TokenError(Exception):
    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


def peek_header(token: str) -> dict:
    try:
        return json.loads(unb64(token.split(".")[0]))
    except (ValueError, IndexError) as exc:
        raise TokenError("malformed-token") from exc


def verify_signature(token: str, jwk: dict) -> dict:
    parts = token.split(".")
    if len(parts) != 3:
        raise TokenError("malformed-token")
    nums = rsa.RSAPublicNumbers(int.from_bytes(unb64(jwk["e"]), "big"),
                                int.from_bytes(unb64(jwk["n"]), "big"))
    try:
        nums.public_key().verify(unb64(parts[2]), f"{parts[0]}.{parts[1]}".encode(),
                                 padding.PKCS1v15(), hashes.SHA256())
        return json.loads(unb64(parts[1]))
    except (InvalidSignature, ValueError) as exc:
        raise TokenError("bad-signature") from exc
