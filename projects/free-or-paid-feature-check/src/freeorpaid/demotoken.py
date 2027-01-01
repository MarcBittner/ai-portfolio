"""A made-up firm's sign-in system: a key pair made at start, and one identity token signed with it."""

import base64
import functools
import hashlib
import json
import secrets
import time

ISSUER = "https://signin.example.org"
AUDIENCE = "lastgood"


def _prime(bits):
    while True:
        n = secrets.randbits(bits) | (3 << (bits - 2)) | 1
        if any(n % p == 0 for p in (3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37)) or (n - 1) % 65537 == 0:
            continue
        d, s = n - 1, 0
        while not d % 2:
            d, s = d // 2, s + 1
        for _ in range(20):
            x = pow(secrets.randbelow(n - 3) + 2, d, n)
            if x in (1, n - 1):
                continue
            for _ in range(s - 1):
                x = x * x % n
                if x == n - 1:
                    break
            else:
                break
        else:
            return n


def _b64(data):
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def _num(n):
    return _b64(n.to_bytes((n.bit_length() + 7) // 8, "big"))


@functools.lru_cache(maxsize=1)
def make():
    """Return (token, public key set). The private key is dropped when this returns."""
    p, q = _prime(1024), _prime(1024)
    n, e = p * q, 65537
    d = pow(e, -1, (p - 1) * (q - 1))
    head = _b64(json.dumps({"alg": "RS256", "kid": "demo"}).encode())
    claims = {"iss": ISSUER, "aud": AUDIENCE, "sub": "u1", "email": "analyst@example.org",
              "exp": int(time.time()) + 10 * 365 * 86400}
    body = _b64(json.dumps(claims).encode())
    size = (n.bit_length() + 7) // 8
    digest = bytes.fromhex("3031300d060960864801650304020105000420") + hashlib.sha256(f"{head}.{body}".encode()).digest()
    padded = b"\x00\x01" + b"\xff" * (size - len(digest) - 3) + b"\x00" + digest
    signature = _b64(pow(int.from_bytes(padded, "big"), d, n).to_bytes(size, "big"))
    return f"{head}.{body}.{signature}", {"keys": [{"kty": "RSA", "kid": "demo", "n": _num(n), "e": _num(e)}]}
