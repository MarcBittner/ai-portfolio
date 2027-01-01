"""The yes is signed together with what the person saw: agent, amount, payee, purpose and an end time."""
import hashlib
import hmac
import json
import secrets
from collections import OrderedDict

SPENT_KEPT = 10_000


class Desk:
    def __init__(self, key: bytes | None = None):
        self.key = key or secrets.token_bytes(32)
        self.spent: OrderedDict[str, None] = OrderedDict()

    def _mac(self, body: str) -> str:
        return hmac.new(self.key, body.encode(), hashlib.sha256).hexdigest()

    def sign(self, seen: dict, not_after: float) -> str:
        body = json.dumps(seen | {"not_after": not_after, "once": secrets.token_hex(8)}, sort_keys=True,
                          separators=(",", ":"))
        return f"{body}|{self._mac(body)}"

    def redeem(self, token: str, agent: str, amount_cents: int, payee: str, now: float) -> str:
        body, _, mac = token.rpartition("|")
        if not hmac.compare_digest(mac.encode(), self._mac(body).encode()):
            return "the signature does not match"
        signed = json.loads(body)
        if signed["once"] in self.spent:
            return "already used"
        if now > signed["not_after"]:
            return "too late, the yes has ended"
        if agent != signed["agent"]:
            return "a different agent is using it"
        if amount_cents != signed["amount_cents"]:
            return "amount differs from what was approved"
        if payee != signed["payee"]:
            return "payee differs from what was approved"
        self.spent[signed["once"]] = None
        while len(self.spent) > SPENT_KEPT:  # each token also ends by time, so old entries can go
            self.spent.popitem(last=False)
        return "accepted"
