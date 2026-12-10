"""Holds the card number. Nothing outside this module can read it back."""
from __future__ import annotations

import hashlib
import hmac
import secrets


def luhn_ok(pan: str) -> bool:
    if not pan.isdigit() or not 13 <= len(pan) <= 19:
        return False
    total = 0
    for i, ch in enumerate(reversed(pan)):
        n = int(ch) * (2 if i % 2 else 1)
        total += n - 9 if n > 9 else n
    return total % 10 == 0


class Vault:
    def __init__(self) -> None:
        self._key = secrets.token_bytes(32)
        self._pans: dict[str, str] = {}

    def enroll(self, pan: str) -> dict:
        pan = pan.replace(" ", "")
        if not luhn_ok(pan):
            raise ValueError("card number fails the checksum")
        card_id = "card_" + secrets.token_hex(6)
        self._pans[card_id] = pan
        return {"card_id": card_id, "last4": pan[-4:]}

    def provision_token(self, card_id: str) -> str:
        if card_id not in self._pans:
            raise KeyError(card_id)
        return "agtok_" + secrets.token_hex(10)

    def cryptogram(self, card_id: str, bound: str) -> str:
        """MAC over the card and exactly what was approved: change any bound field and it no longer verifies."""
        msg = f"{self._pans[card_id]}|{bound}".encode()
        return hmac.new(self._key, msg, hashlib.sha256).hexdigest()[:32]

    def verify(self, card_id: str, bound: str, cryptogram: str) -> bool:
        return hmac.compare_digest(self.cryptogram(card_id, bound), cryptogram)
