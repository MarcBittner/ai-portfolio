"""Short-lived signed passes, made by code from the person's task before the AI reads anything."""

import secrets
import time

import jwt

KEY = secrets.token_bytes(32)
AUDIENCE = "payment-tools"
LIFETIME = 600


def _sign(claims: dict, audience: str, age: int) -> str:
    start = int(time.time()) - age
    return jwt.encode({**claims, "aud": audience, "iat": start, "exp": start + LIFETIME}, KEY, algorithm="HS256")


def issue(invoice: str, supplier: str, max_amount: int, age: int = 0, audience: str = AUDIENCE) -> str:
    detail = {"type": "invoice_payment", "invoice": invoice, "supplier": supplier,
              "max_amount": max_amount, "currency": "USD"}
    return _sign({"sub": "agent:payment-run", "authorization_details": [detail]}, audience, age)


def issue_colleague(name: str, supplier: str) -> str:
    detail = {"type": "bank_change_confirmation", "supplier": supplier}
    return _sign({"sub": "person:accounts", "name": name, "authorization_details": [detail]}, AUDIENCE, 0)


def verify(token: str) -> dict:
    return jwt.decode(token, KEY, algorithms=["HS256"], audience=AUDIENCE,
                      options={"require": ["exp", "aud", "sub", "authorization_details"]})
