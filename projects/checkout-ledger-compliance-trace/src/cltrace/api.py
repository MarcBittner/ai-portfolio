from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .pipeline import Rejected, Shop
from .review import review

app = FastAPI(title="Checkout ledger compliance trace", version="0.1.0")
shop = Shop()
STATIC = Path(__file__).parent / "static"


class CheckoutIn(BaseModel):
    order_id: str = Field(min_length=1, max_length=40, pattern=r"^[A-Za-z0-9_-]+$")
    amount_cents: int = Field(gt=0, le=10_000_000)
    disclosure_shown: bool = True


class RefundIn(BaseModel):
    order_id: str
    amount_cents: int = Field(gt=0, le=10_000_000)
    days_since_purchase: int = Field(ge=0, le=3650)
    approver: str | None = None


class FlagsIn(BaseModel):
    ledger_down: bool | None = None
    duplicate_next: bool | None = None


class ReviewIn(BaseModel):
    change: str = Field(min_length=1, max_length=600)
    removes: list[str] = []


def _wrap(fn, *a):
    try:
        return fn(*a)
    except Rejected as e:
        raise HTTPException(422, {"rule": e.rule, "message": e.message}) from e


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/api/state")
def state() -> dict:
    return shop.state()


@app.post("/api/checkout")
def checkout(body: CheckoutIn, idempotency_key: str = Header(min_length=1, max_length=80)) -> dict:
    return _wrap(shop.checkout, idempotency_key, body.order_id, body.amount_cents, body.disclosure_shown)


@app.post("/api/refund")
def refund(body: RefundIn) -> dict:
    return _wrap(shop.refund, body.order_id, body.amount_cents, body.days_since_purchase, body.approver)


@app.post("/api/flags")
def flags(body: FlagsIn) -> dict:
    if body.ledger_down is not None:
        shop.ledger_down = body.ledger_down
    if body.duplicate_next is not None:
        shop.duplicate_next = body.duplicate_next
    return {"ledger_down": shop.ledger_down, "duplicate_next": shop.duplicate_next}


@app.post("/api/deliver")
def deliver() -> dict:
    return shop.deliver()


@app.post("/api/replay-dead")
def replay_dead() -> dict:
    return shop.replay_dead()


@app.get("/api/evidence")
def evidence() -> dict:
    return shop.evidence()


@app.post("/api/tamper")
def tamper() -> dict:
    shop.tamper()
    return shop.evidence()


@app.post("/api/review")
def review_change(body: ReviewIn) -> dict:
    return review(body.change, body.removes)


@app.post("/api/reset")
def reset() -> dict:
    shop.reset()
    return {"ok": True}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
