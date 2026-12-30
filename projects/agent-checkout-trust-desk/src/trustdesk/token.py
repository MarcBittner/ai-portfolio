"""RS256 tokens with the standard library. A demo issuer: the key is made at start and never stored."""

import base64
import functools
import hashlib
import json
import math
import secrets

_SHA256 = bytes.fromhex("3031300d060960864801650304020105000420")


class BadToken(Exception):
    pass


def b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _probable_prime(n: int) -> bool:
    d, r = n - 1, 0
    while d % 2 == 0:
        d, r = d // 2, r + 1
    for _ in range(24):
        x = pow(secrets.randbelow(n - 3) + 2, d, n)
        if x in (1, n - 1):
            continue
        for _ in range(r - 1):
            x = x * x % n
            if x == n - 1:
                break
        else:
            return False
    return True


def _prime(bits: int) -> int:
    small = math.prod(p for p in range(3, 2000, 2) if all(p % q for q in range(3, int(p**0.5) + 1, 2)))
    while True:
        n = secrets.randbits(bits) | (3 << (bits - 2)) | 1
        if math.gcd(n, small) == 1 and math.gcd(n - 1, 65537) == 1 and _probable_prime(n):
            return n


@functools.lru_cache(maxsize=1)
def key() -> tuple[int, int, int]:
    p, q = _prime(1024), _prime(1024)
    return p * q, 65537, pow(65537, -1, (p - 1) * (q - 1))


def _padded(message: bytes, size: int) -> int:
    tail = _SHA256 + hashlib.sha256(message).digest()
    return int.from_bytes(b"\x00\x01" + b"\xff" * (size - len(tail) - 3) + b"\x00" + tail, "big")


def jwks() -> dict:
    n, e, _ = key()
    return {"keys": [{"kty": "RSA", "alg": "RS256", "use": "sig", "kid": "demo-1", "n": b64(n.to_bytes(256, "big")), "e": "AQAB"}]}


def sign(claims: dict) -> str:
    n, _, d = key()
    body = b64(json.dumps({"alg": "RS256", "typ": "JWT", "kid": "demo-1"}).encode()) + "." + b64(json.dumps(claims).encode())
    return body + "." + b64(pow(_padded(body.encode(), 256), d, n).to_bytes(256, "big"))


def verify(token: str) -> dict:
    n, e, _ = key()
    try:
        head, body, sig = token.split(".")
        header = json.loads(unb64(head))
        if header.get("alg") != "RS256":
            raise BadToken(f"algorithm {str(header.get('alg'))[:20]!r} is not accepted, only RS256")
        s = int.from_bytes(unb64(sig), "big")
        if s >= n or pow(s, e, n) != _padded(f"{head}.{body}".encode(), 256):
            raise BadToken("signature does not match the published key")
        claims = json.loads(unb64(body))
        if not isinstance(claims, dict):
            raise BadToken("claims are not an object")
        return claims
    except BadToken:
        raise
    except (ValueError, TypeError, AttributeError, RecursionError) as err:
        raise BadToken("this is not a signed token") from err
