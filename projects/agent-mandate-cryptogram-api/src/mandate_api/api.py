from __future__ import annotations

import time
from collections import OrderedDict
from pathlib import Path
from threading import Lock
from typing import Annotated

from fastapi import Depends, FastAPI, Header, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from pydantic import BaseModel, Field

from . import agent, llm
from .core import MERCHANTS, ApiError, Wallet
from .evaluate import run_eval
from .telemetry import scrub

app = FastAPI(title="Agent mandate and cryptogram API", version="0.1.0")
_sessions: OrderedDict[str, Wallet] = OrderedDict()
_sessions_lock = Lock()
STATIC = Path(__file__).parent / "static"


def wallet(x_session: str = Header(default="anonymous", max_length=64)) -> Wallet:
    with _sessions_lock:
        w = _sessions.pop(x_session, None) or Wallet()
        _sessions[x_session] = w
        while len(_sessions) > 100:
            _sessions.popitem(last=False)
        return w


W = Annotated[Wallet, Depends(wallet)]


@app.exception_handler(ApiError)
def api_error(_: Request, e: ApiError):
    return JSONResponse({"error": {"code": e.code, "message": e.message}}, status_code=e.status)


@app.exception_handler(RequestValidationError)
def validation_error(_: Request, e: RequestValidationError):
    # The default body echoes the input, which could be a card number.
    fields = [".".join(str(p) for p in err["loc"]) for err in e.errors()]
    return JSONResponse({"error": {"code": "invalid_request", "message": "check: " + ", ".join(fields)}}, status_code=422)


def traced(w: Wallet, operation: str, fn, **attrs):
    started = time.perf_counter()
    try:
        result = fn()
    except ApiError as e:
        w.telemetry.record(operation, e.code, started, **attrs)
        raise
    outcome = result.get("status") or result.get("result") or "ok"
    span = w.telemetry.record(operation, outcome, started, **attrs)
    return result | {"trace_id": span["trace_id"]}


def public_card(card: dict) -> dict:
    return {k: card[k] for k in ("card_id", "last4", "status", "token", "challenge")}


class Enroll(BaseModel):
    pan: str = Field(max_length=23)


class Verify(BaseModel):
    otp: str = Field(max_length=6, pattern=r"^\d*$")
    attestation: str = Field(max_length=64, pattern=r"^[0-9a-f]*$")


class MandateIn(BaseModel):
    card_id: str
    agent: str = Field(max_length=40)
    merchants: list[str] = Field(max_length=10)
    per_purchase_cents: int = Field(ge=0, le=10_000_000)
    total_cents: int = Field(ge=0, le=10_000_000)
    confirm_over_cents: int = Field(ge=0, le=10_000_000)
    days: int = Field(default=7, ge=1, le=365)


class Signed(BaseModel):
    attestation: str = Field(max_length=64, pattern=r"^[0-9a-f]*$")


class IntentIn(BaseModel):
    mandate_id: str
    agent: str = Field(max_length=40)
    merchant: str = Field(max_length=40)
    amount_cents: int = Field(ge=0, le=10_000_000)
    description: str = Field(default="", max_length=200)


class Authorize(BaseModel):
    intent_id: str
    merchant: str = Field(max_length=40)
    amount_cents: int
    cryptogram: str = Field(max_length=64, pattern=r"^[0-9a-f]*$")


class Draft(BaseModel):
    text: str = Field(max_length=400)
    use_llm: bool = False


class Shop(BaseModel):
    page: str = Field(pattern="^(normal|large|injected)$")
    use_llm: bool = False


@app.get("/health")
def health():
    return {"ok": True, "llm_gateway": llm.enabled()}


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/v1/merchants")
def merchants():
    return MERCHANTS


@app.post("/v1/cards", status_code=201)
def enroll(body: Enroll, w: W):
    return traced(w, "card.enroll", lambda: public_card(w.enroll_card(body.pan)))


@app.post("/v1/cards/{card_id}/verify")
def verify(card_id: str, body: Verify, w: W):
    return traced(w, "token.provision", lambda: public_card(w.verify_card(card_id, body.otp, body.attestation)), card_id=card_id)


@app.post("/v1/mandates", status_code=201)
def create_mandate(body: MandateIn, w: W):
    return traced(w, "mandate.create", lambda: dict(w.create_mandate(**body.model_dump())))


@app.post("/v1/mandates/{mandate_id}/approve")
def approve(mandate_id: str, body: Signed, w: W):
    return traced(w, "mandate.approve", lambda: dict(w.approve_mandate(mandate_id, body.attestation)), mandate_id=mandate_id)


@app.post("/v1/mandates/{mandate_id}/revoke")
def revoke(mandate_id: str, w: W):
    return traced(w, "mandate.revoke", lambda: dict(w.revoke_mandate(mandate_id)), mandate_id=mandate_id)


@app.post("/v1/intents", status_code=201)
def create_intent(body: IntentIn, w: W, idempotency_key: str = Header(default="", max_length=80)):
    return traced(w, "intent.create", lambda: dict(w.create_intent(**body.model_dump(), key=idempotency_key)),
                  merchant=body.merchant, amount_cents=body.amount_cents, description=body.description)


@app.post("/v1/intents/{intent_id}/confirm")
def confirm(intent_id: str, body: Signed, w: W):
    return traced(w, "intent.confirm", lambda: dict(w.confirm_intent(intent_id, body.attestation)), intent_id=intent_id)


@app.post("/v1/intents/{intent_id}/cryptogram")
def cryptogram(intent_id: str, w: W):
    return traced(w, "cryptogram.issue", lambda: w.issue_cryptogram(intent_id), intent_id=intent_id)


@app.post("/v1/network/authorize")
def authorize(body: Authorize, w: W):
    return traced(w, "network.authorize", lambda: w.authorize(**body.model_dump()), intent_id=body.intent_id)


@app.post("/demo/device/{card_id}")
def device(card_id: str, kind: str, w: W, ref: str = ""):
    """Demo only: plays the cardholder's phone (reads the texted code, signs what is on screen)."""
    card = w._card(card_id)
    if kind == "card":
        return {"otp": card["otp"], "attestation": w.attest(card, card["challenge"])}
    if kind == "mandate":
        return {"attestation": w.attest(card, w.mandate_text(w._mandate(ref)))}
    return {"attestation": w.attest(card, w.intent_text(w._intent(ref)))}


@app.post("/demo/clock")
def clock(seconds: int, w: W):
    w.offset += max(0, min(seconds, 86400 * 40))
    return {"advanced_seconds": seconds}


@app.post("/demo/draft-mandate")
def draft(body: Draft, x_session: str = Header(default="")):
    return agent.draft_mandate(scrub(body.text), body.use_llm, x_session)


@app.post("/demo/agent-shop")
def shop(body: Shop, x_session: str = Header(default="")):
    return agent.shop(body.page, body.use_llm, x_session)


@app.get("/demo/traces")
def traces(w: W):
    return list(w.telemetry.log)[:30]


@app.get("/metrics", response_class=PlainTextResponse)
def metrics(w: W):
    return w.telemetry.prometheus()


@app.get("/demo/eval")
def eval_report():
    return run_eval()
