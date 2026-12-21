import hashlib
import hmac
import json

SECRET = b"whsec_sandbox_demo"
TOLERANCE_S = 300
BACKOFF_S = (0, 60, 360, 2160)


def sign(body: str, ts: int, secret: bytes = SECRET) -> str:
    mac = hmac.new(secret, f"{ts}.{body}".encode(), hashlib.sha256).hexdigest()
    return f"t={ts},v1={mac}"


def verify(body: str, header: str, now: int, secret: bytes = SECRET) -> bool:
    try:
        parts = dict(p.split("=", 1) for p in header.split(","))
        ts = int(parts["t"])
    except (ValueError, KeyError):
        return False
    if abs(now - ts) > TOLERANCE_S:
        return False
    return hmac.compare_digest(sign(body, ts, secret), f"t={ts},v1={parts.get('v1', '')}")


class Receiver:
    def __init__(self, mode: str = "healthy"):
        self.mode = mode
        self.seen: dict[str, dict] = {}

    def handle(self, body: str, header: str, now: int, attempt: int) -> int:
        if self.mode == "down" and attempt < 3:
            return 503
        secret = b"stale" if self.mode == "stale_secret" else SECRET
        if not verify(body, header, now, secret):
            return 401
        ev = json.loads(body)
        self.seen.setdefault(ev["id"], ev)
        return 200


def deliver(event: dict, receiver: Receiver, clock0: int) -> list[dict]:
    body = json.dumps(event, sort_keys=True, separators=(",", ":"))
    attempts = []
    for n, delay in enumerate(BACKOFF_S, start=1):
        at = clock0 + delay
        status = receiver.handle(body, sign(body, at), at, n)
        attempts.append({"event": event["id"], "type": event["type"], "attempt": n, "at_s": delay, "status": status})
        if status == 200:
            break
    return attempts
