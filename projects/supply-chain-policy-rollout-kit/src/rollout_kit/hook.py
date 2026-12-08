"""Signed alert delivery: HMAC-SHA256 over the raw body, delivery id for idempotency."""
from __future__ import annotations

import hashlib
import hmac
import json

SECRET = b"demo-shared-secret"


def sign(body: bytes, secret: bytes = SECRET) -> str:
    return "sha256=" + hmac.new(secret, body, hashlib.sha256).hexdigest()


def payload(alert: dict, delivery_id: str) -> bytes:
    return json.dumps({"id": delivery_id, "repo": alert["repo"], "package": alert["pkg"],
                       "rule": alert["rule"], "bucket": alert["bucket"], "why": alert["why"]},
                      sort_keys=True, separators=(",", ":")).encode()


def slack_text(p: dict) -> str:
    icon = {"page": ":rotating_light:", "ticket": ":ticket:"}.get(p["bucket"], ":memo:")
    return f"{icon} *{p['package']}* in `{p['repo']}`: {p['why']} (rule `{p['rule']}`, {p['bucket']})"


class Receiver:
    def __init__(self):
        self.seen: dict[str, str] = {}
        self.outbox: list[dict] = []

    def receive(self, body: bytes, signature: str, delivery_id: str) -> tuple[int, dict]:
        if not signature or not hmac.compare_digest(signature, sign(body)):
            return 401, {"status": "rejected", "reason": "signature does not match the body"}
        try:
            p = json.loads(body)
        except ValueError:
            return 400, {"status": "rejected", "reason": "body is not JSON"}
        if not delivery_id or p.get("id") != delivery_id:
            return 400, {"status": "rejected", "reason": "delivery id missing or different from body id"}
        if delivery_id in self.seen:
            return 200, {"status": "duplicate", "reason": "already delivered; nothing posted"}
        self.seen[delivery_id] = p["package"]
        msg = {"delivery": delivery_id, "text": slack_text(p)}
        self.outbox.append(msg)
        return 200, {"status": "delivered", "message": msg}
