from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Header, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from .ledger import BEHAVIOURS, Ledger, Rejected

app = FastAPI(title="Instant pay ledger")
ledger = Ledger()
MAX_PAYOUTS = 200


class PayoutRequest(BaseModel):
    worker: str
    cents: int = Field(gt=0, le=1_000_000)
    rail: Literal["card", "ach"]
    behaviour: Literal[BEHAVIOURS] = "ok"


@app.exception_handler(Rejected)
def rejected(_: Request, exc: Rejected):
    return JSONResponse({"detail": str(exc)}, status_code=exc.status)


@app.get("/")
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/state")
def state():
    return ledger.state()


@app.post("/api/payouts")
def create_payout(body: PayoutRequest, idempotency_key: str = Header(min_length=8, max_length=80)):
    with ledger.lock:
        if len(ledger.state()["payouts"]) >= MAX_PAYOUTS:
            raise Rejected("demo is full: press Reset demo")
    payout, replayed = ledger.request_payout(idempotency_key, body.worker, body.cents, body.rail, body.behaviour)
    return {"payout": payout, "replayed": replayed}


@app.post("/api/payouts/{pid}/retry")
def retry(pid: str):
    if ledger.payout(pid)["state"] != "unknown":
        raise Rejected("only a payout with an unknown outcome is retried")
    with ledger.tx():
        status = ledger.partner_call(pid, ledger.payout(pid)["cents"], "ok")
        ledger.move(pid, "settled" if status == "paid" else "failed", "retry",
                    f"asked the partner again with the same reference: {status}, no second payment")
    return ledger.payout(pid)


@app.post("/api/payouts/{pid}/return")
def bank_return(pid: str):
    return {"result": ledger.bank_return(pid)}


@app.post("/api/workers/{wid}/advance")
def advance(wid: str):
    return {"step": ledger.advance_onboarding(wid)}


@app.get("/api/reconciliation")
def reconciliation():
    return ledger.reconcile()


@app.post("/api/reconciliation/{pid}/apply")
def apply(pid: str):
    return ledger.apply_partner_record(pid)


@app.post("/webhooks/partner")
async def webhook(request: Request, x_signature: str = Header(default="")):
    body = await request.body()
    if len(body) > 4096:
        raise Rejected("webhook too large", 413)
    return {"result": ledger.webhook(body, x_signature)}


@app.post("/api/reset")
def reset():
    ledger.reset()
    return {"ok": True}
