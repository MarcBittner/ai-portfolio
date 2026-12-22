"""A stand-in for Stripe's webhook: same signature scheme, no account and no money."""
import hashlib
import hmac
import time

SECRET = b"whsec_demo_published_constant"


def sign(body: str, stamp: int | None = None) -> str:
    stamp = int(time.time()) if stamp is None else stamp
    mac = hmac.new(SECRET, f"{stamp}.{body}".encode(), hashlib.sha256).hexdigest()
    return f"t={stamp},v1={mac}"


def verify(body: str, header: str, tolerance: int = 300) -> bool:
    try:
        parts = dict(p.split("=", 1) for p in header.split(","))
        stamp = int(parts["t"])
    except (ValueError, KeyError):
        return False
    return abs(time.time() - stamp) <= tolerance and hmac.compare_digest(sign(body, stamp), header)
