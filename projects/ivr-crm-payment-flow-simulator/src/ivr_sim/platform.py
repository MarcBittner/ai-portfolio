"""Deterministic mock CRM, billing and payment APIs behind one OAuth token endpoint. Time is a logical clock in ms."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .data import BILLING, CRM, STALE_TOKEN, VALID_TOKEN


@dataclass
class Response:
    status: int
    body: dict[str, Any]
    latency_ms: int
    retry_after: int | None = None


@dataclass
class Platform:
    scenario: str
    charges: list[dict[str, Any]] = field(default_factory=list)
    idem: dict[str, dict[str, Any]] = field(default_factory=dict)
    billing_calls: int = 0
    notes: int = 0
    callbacks: int = 0

    def initial_token(self) -> str | None:
        return STALE_TOKEN if self.scenario == "token_expired" else None

    def token(self) -> Response:
        return Response(200, {"access_token": VALID_TOKEN, "expires_in": 3600, "token_type": "Bearer"}, 140)

    def handle(self, op: str, args: dict[str, Any], token: str | None, idem_key: str | None, t_ms: int) -> Response:
        if token != VALID_TOKEN:
            return Response(401, {"error": "invalid_token"}, 60)
        if op == "crm.lookup":
            rec = CRM.get(args["account"])
            return Response(200, dict(rec), 160) if rec else Response(404, {"error": "account_not_found"}, 90)
        if op == "crm.note":
            self.notes += 1
            return Response(201, {"id": f"note_{self.notes}"}, 140)
        if op == "crm.create_callback":
            self.callbacks += 1
            return Response(201, {"id": f"cb_{self.callbacks}"}, 140)
        if op == "billing.balance":
            self.billing_calls += 1
            if self.scenario == "rate_limited" and self.billing_calls <= 2:
                return Response(429, {"error": "rate_limited"}, 40, retry_after=2)
            amount = BILLING.get(args["account"])
            if amount is None:
                return Response(404, {"error": "account_not_found"}, 90)
            key = "amount_due" if self.scenario == "field_renamed" else "balance_due"
            return Response(200, {"account": args["account"], key: amount, "currency": "USD"}, 180)
        if op == "payments.charge":
            if idem_key and idem_key in self.idem:
                return Response(200, {**self.idem[idem_key], "replayed": True}, 150)
            charge = {"id": f"ch_{len(self.charges) + 1}", "status": "succeeded", "amount": args["amount"], "account": args["account"]}
            self.charges.append({**charge, "idempotency_key": idem_key, "at_ms": t_ms})
            if idem_key:
                self.idem[idem_key] = charge
            slow = self.scenario == "slow_payment" and len(self.charges) == 1
            return Response(201, charge, 9000 if slow else 220)
        return Response(400, {"error": "unknown_operation"}, 20)
