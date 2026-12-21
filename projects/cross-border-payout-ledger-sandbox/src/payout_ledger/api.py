from pathlib import Path

from fastapi import FastAPI, Header, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from . import service as svc
from .partners import SCENARIOS
from .webhooks import Receiver

app = FastAPI(title="cross-border-payout-ledger-sandbox")
STATIC = Path(__file__).parent / "static"
world = svc.World()
API_VERSIONS = ("2026-11-01", "2026-12-01")


@app.exception_handler(svc.ApiError)
async def api_error(_: Request, e: svc.ApiError):
    return JSONResponse({"error": {"code": e.code, "message": e.message}}, status_code=e.status)


class QuoteIn(BaseModel):
    src: str
    dst: str
    send_minor: int


class PayoutIn(BaseModel):
    quote_id: str
    beneficiary: str
    scenario: str = "ok"


class ReconIn(BaseModel):
    day: str = "2026-12-19"
    tamper: bool = False


class ReceiverIn(BaseModel):
    mode: str = "healthy"


def shape(p: dict, version: str) -> dict:
    if version >= "2026-12-01":
        return p
    legacy = {k: v for k, v in p.items() if k not in ("paid_minor", "target_minor")}
    legacy["amount_paid"] = p["paid_minor"]
    return legacy


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/v1/scenarios")
def scenarios():
    return SCENARIOS


@app.post("/v1/quotes")
def quote(body: QuoteIn):
    with world.lock:
        return svc.new_quote(world, body.src, body.dst, body.send_minor)


@app.post("/v1/payouts")
def payout(body: PayoutIn, idempotency_key: str | None = Header(None), api_version: str = Header("2026-12-01")):
    if api_version not in API_VERSIONS:
        raise svc.ApiError(400, "unsupported_version", f"supported: {list(API_VERSIONS)}")
    with world.lock:
        p, replay = svc.create_payout(world, idempotency_key, body.quote_id, body.beneficiary, body.scenario)
    return JSONResponse(shape(p, api_version), headers={"Idempotent-Replay": str(replay).lower()})


@app.get("/v1/payouts/{pid}")
def get_payout(pid: str, api_version: str = Header("2026-12-01")):
    p = world.payouts.get(pid)
    if p is None:
        raise svc.ApiError(404, "payout_not_found", pid)
    return shape(p, api_version)


@app.get("/v1/ledger")
def ledger():
    return {"entries": world.ledger.entries, "balances": world.ledger.balances(), "trial_balance": world.ledger.trial_balance(),
            "transactions": len(world.ledger.txns)}


@app.post("/v1/ledger/reverse/{txn}")
def reverse(txn: str):
    try:
        return world.ledger.reverse(txn, "manual reversal")
    except ValueError as e:
        raise svc.ApiError(404, "unknown_transaction", str(e)) from e


@app.get("/v1/webhooks")
def webhooks():
    return {"events": world.events, "deliveries": world.deliveries, "receiver_mode": world.receiver.mode,
            "receiver_processed": len(world.receiver.seen)}


@app.post("/v1/webhooks/receiver")
def set_receiver(body: ReceiverIn):
    if body.mode not in ("healthy", "down", "stale_secret"):
        raise svc.ApiError(422, "unknown_mode", body.mode)
    world.receiver.mode = body.mode
    return {"mode": body.mode}


@app.post("/v1/reconciliation")
def recon(body: ReconIn):
    with world.lock:
        return svc.reconcile(world, body.day, body.tamper)


@app.post("/v1/sandbox/reset")
def reset():
    global world
    with world.lock:
        world.__dict__.update(svc.World().__dict__)
        world.receiver = Receiver()
    return {"reset": True}
