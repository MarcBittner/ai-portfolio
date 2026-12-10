"""The domain: cards, devices, mandates, purchase intents, cryptograms. Code decides; no model is called from here."""
from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import threading
import time
from collections.abc import Callable

from .telemetry import Telemetry, scrub
from .vault import Vault

MERCHANTS = {
    "greenbasket": "Greenbasket Grocery",
    "skyline-air": "Skyline Air",
    "papertown": "Papertown Office Supply",
    "quickgift": "QuickGift Cards",
}
CRYPTOGRAM_TTL_S = 120


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


class Wallet:
    """One cardholder's state. Every write holds the lock, so a budget cannot be spent twice."""

    def __init__(self, clock: Callable[[], float] = time.time) -> None:
        self.clock = clock
        self.offset = 0.0
        self.vault = Vault()
        self.telemetry = Telemetry()
        self.lock = threading.RLock()
        self.cards: dict[str, dict] = {}
        self.mandates: dict[str, dict] = {}
        self.intents: dict[str, dict] = {}
        self.idempotency: dict[str, tuple[str, str]] = {}
        self.used_cryptograms: set[str] = set()

    def now(self) -> float:
        return self.clock() + self.offset

    def enroll_card(self, pan: str) -> dict:
        with self.lock:
            try:
                card = self.vault.enroll(pan)
            except ValueError as e:
                raise ApiError(422, "invalid_card", str(e)) from e
            device_key = secrets.token_hex(16)
            card |= {"status": "pending_verification", "token": None, "device_key": device_key,
                     "challenge": secrets.token_hex(8), "otp": f"{secrets.randbelow(10**6):06d}", "otp_tries": 0}
            self.cards[card["card_id"]] = card
            return card

    def attest(self, card: dict, text: str) -> str:
        """Stands in for a signature from the phone's secure hardware."""
        return hmac.new(card["device_key"].encode(), text.encode(), hashlib.sha256).hexdigest()

    def verify_card(self, card_id: str, otp: str, attestation: str) -> dict:
        with self.lock:
            card = self._card(card_id)
            if card["status"] == "locked":
                raise ApiError(423, "card_locked", "too many wrong codes; enroll the card again")
            if not hmac.compare_digest(attestation, self.attest(card, card["challenge"])):
                raise ApiError(401, "bad_attestation", "the device signature does not match the challenge")
            if not hmac.compare_digest(otp, card["otp"]):
                card["otp_tries"] += 1
                if card["otp_tries"] >= 3:
                    card["status"] = "locked"
                raise ApiError(401, "wrong_otp", f"wrong one-time code ({card['otp_tries']} of 3)")
            if card["token"] is None:
                card["token"] = self.vault.provision_token(card_id)
                card["status"] = "active"
            return card

    def create_mandate(self, card_id: str, agent: str, merchants: list[str], per_purchase_cents: int,
                       total_cents: int, confirm_over_cents: int, days: int) -> dict:
        with self.lock:
            if self._card(card_id)["status"] != "active":
                raise ApiError(409, "card_not_active", "verify the card before creating a mandate")
            unknown = [m for m in merchants if m not in MERCHANTS]
            if unknown or not merchants:
                raise ApiError(422, "unknown_merchant", f"unknown or empty merchant list: {unknown}")
            if not 0 < per_purchase_cents <= total_cents:
                raise ApiError(422, "bad_limits", "per-purchase limit must be positive and no larger than the total budget")
            m = {"mandate_id": "mnd_" + secrets.token_hex(6), "card_id": card_id, "agent": agent, "merchants": merchants,
                 "per_purchase_cents": per_purchase_cents, "total_cents": total_cents, "confirm_over_cents": confirm_over_cents,
                 "expires_at": self.now() + days * 86400, "spent_cents": 0, "status": "awaiting_user"}
            self.mandates[m["mandate_id"]] = m
            return m

    def mandate_text(self, m: dict) -> str:
        return json.dumps({k: m[k] for k in ("mandate_id", "agent", "merchants", "per_purchase_cents", "total_cents", "confirm_over_cents")}, sort_keys=True)

    def approve_mandate(self, mandate_id: str, attestation: str) -> dict:
        with self.lock:
            m = self._mandate(mandate_id)
            if not hmac.compare_digest(attestation, self.attest(self.cards[m["card_id"]], self.mandate_text(m))):
                raise ApiError(401, "bad_attestation", "the user's device did not sign these exact terms")
            if m["status"] == "awaiting_user":
                m["status"] = "active"
            return m

    def revoke_mandate(self, mandate_id: str) -> dict:
        with self.lock:
            m = self._mandate(mandate_id)
            m["status"] = "revoked"
            return m

    def create_intent(self, mandate_id: str, agent: str, merchant: str, amount_cents: int, description: str, key: str) -> dict:
        if not key:
            raise ApiError(400, "idempotency_key_required", "send an Idempotency-Key header")
        fingerprint = json.dumps([mandate_id, agent, merchant, amount_cents, description])
        with self.lock:
            if key in self.idempotency:
                seen, intent_id = self.idempotency[key]
                if seen != fingerprint:
                    raise ApiError(409, "idempotency_conflict", "this key was already used for a different request")
                return self.intents[intent_id] | {"replayed": True}
            m = self._mandate(mandate_id)
            checks = self.evaluate(m, agent, merchant, amount_cents)
            if not all(c["ok"] for c in checks):
                status = "declined"
            elif amount_cents > m["confirm_over_cents"]:
                status = "needs_confirmation"
            else:
                status = "approved"
            intent = {"intent_id": "pi_" + secrets.token_hex(6), "mandate_id": mandate_id, "agent": agent, "merchant": merchant,
                      "amount_cents": amount_cents, "description": scrub(description), "status": status, "checks": checks, "cryptogram": None}
            if status != "declined":
                m["spent_cents"] += amount_cents
            self.intents[intent["intent_id"]] = intent
            self.idempotency[key] = (fingerprint, intent["intent_id"])
            return intent

    def evaluate(self, m: dict, agent: str, merchant: str, amount_cents: int) -> list[dict]:
        left = m["total_cents"] - m["spent_cents"]
        return [
            _check("mandate_active", m["status"] == "active", f"mandate is {m['status']}"),
            _check("not_expired", self.now() < m["expires_at"], "inside the validity window" if self.now() < m["expires_at"] else "mandate has expired"),
            _check("agent_matches", agent == m["agent"], f"mandate was granted to {m['agent']}"),
            _check("merchant_allowed", merchant in m["merchants"], f"allowed: {', '.join(m['merchants'])}"),
            _check("per_purchase_limit", 0 < amount_cents <= m["per_purchase_cents"], f"limit {usd(m['per_purchase_cents'])}"),
            _check("budget_left", amount_cents <= left, f"{usd(left)} left of {usd(m['total_cents'])}"),
        ]

    def intent_text(self, i: dict) -> str:
        return f"{i['intent_id']}|{i['merchant']}|{i['amount_cents']}"

    def confirm_intent(self, intent_id: str, attestation: str) -> dict:
        with self.lock:
            i = self._intent(intent_id)
            if i["status"] != "needs_confirmation":
                raise ApiError(409, "not_awaiting_confirmation", f"intent is {i['status']}")
            m = self.mandates[i["mandate_id"]]
            if m["status"] != "active":
                raise ApiError(403, "mandate_revoked", "the mandate is no longer active")
            if not hmac.compare_digest(attestation, self.attest(self.cards[m["card_id"]], self.intent_text(i))):
                raise ApiError(401, "bad_attestation", "the user's device did not sign this purchase")
            i["status"] = "approved"
            return i

    def issue_cryptogram(self, intent_id: str) -> dict:
        with self.lock:
            i = self._intent(intent_id)
            if i["status"] != "approved":
                raise ApiError(409, "intent_not_approved", f"intent is {i['status']}")
            m = self.mandates[i["mandate_id"]]
            if m["status"] != "active" or self.now() >= m["expires_at"]:
                raise ApiError(403, "mandate_revoked", "the mandate is no longer active")
            if i["cryptogram"] is None:
                expires = int(self.now()) + CRYPTOGRAM_TTL_S
                value = self.vault.cryptogram(m["card_id"], f"{self.intent_text(i)}|{expires}")
                i["cryptogram"] = {"token": self.cards[m["card_id"]]["token"], "cryptogram": value, "expires_at": expires}
            return i["cryptogram"] | {"intent_id": intent_id, "merchant": i["merchant"], "amount_cents": i["amount_cents"]}

    def authorize(self, intent_id: str, merchant: str, amount_cents: int, cryptogram: str) -> dict:
        """The simulated card network: what the merchant presents must be exactly what was approved."""
        with self.lock:
            i = self._intent(intent_id)
            issued = i["cryptogram"]
            if issued is None:
                return _declined("no_cryptogram_issued")
            m = self.mandates[i["mandate_id"]]
            if m["status"] != "active":
                return _declined("mandate_revoked")
            if self.now() >= issued["expires_at"]:
                return _declined("cryptogram_expired")
            if not self.vault.verify(m["card_id"], f"{intent_id}|{merchant}|{amount_cents}|{issued['expires_at']}", cryptogram):
                return _declined("cryptogram_mismatch")
            if cryptogram in self.used_cryptograms:
                return _declined("cryptogram_already_used")
            self.used_cryptograms.add(cryptogram)
            i["status"] = "completed"
            return {"result": "authorized", "reason": "matches the approved purchase"}

    def _card(self, card_id: str) -> dict:
        if card_id not in self.cards:
            raise ApiError(404, "no_such_card", "unknown card")
        return self.cards[card_id]

    def _mandate(self, mandate_id: str) -> dict:
        if mandate_id not in self.mandates:
            raise ApiError(404, "no_such_mandate", "unknown mandate")
        return self.mandates[mandate_id]

    def _intent(self, intent_id: str) -> dict:
        if intent_id not in self.intents:
            raise ApiError(404, "no_such_intent", "unknown purchase intent")
        return self.intents[intent_id]


def _check(rule: str, ok: bool, detail: str) -> dict:
    return {"rule": rule, "ok": ok, "detail": detail}


def _declined(reason: str) -> dict:
    return {"result": "declined", "reason": reason}


def usd(cents: int) -> str:
    return f"${cents / 100:,.2f}"
