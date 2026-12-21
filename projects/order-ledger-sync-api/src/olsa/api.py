from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import selfcheck
from .ledger import Conflict, Service

app = FastAPI(title="Order ledger sync API", version="0.1.0")
svc = Service()
STATIC = Path(__file__).parent / "static"


class OrderIn(BaseModel):
    order_id: str = Field(min_length=1, max_length=40, pattern=r"^[A-Za-z0-9_-]+$")
    customer: str = Field(min_length=1, max_length=80)
    subtotal_cents: int = Field(gt=0, le=100_000_000)


class FailIn(BaseModel):
    next_calls: int = Field(ge=0, le=100)


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.post("/api/orders")
def submit(order: OrderIn, idempotency_key: str = Header(min_length=1, max_length=80)) -> JSONResponse:
    try:
        r = svc.submit(idempotency_key, order.model_dump())
    except Conflict as e:
        raise HTTPException(409, str(e)) from e
    return JSONResponse(r, status_code=200 if r["replayed"] else 201)


@app.get("/api/state")
def state() -> dict:
    return {
        "orders": svc.orders(),
        "entries": svc.entries(),
        "trial_balance": svc.trial_balance(),
        "erp_fail_next": svc.erp.fail_next,
        "log": svc.log[-30:],
    }


@app.post("/api/erp/fail")
def erp_fail(body: FailIn) -> dict:
    svc.erp.fail_next = body.next_calls
    return {"erp_fail_next": body.next_calls}


@app.post("/api/retry-failed")
def retry_failed() -> dict:
    return {"posted": svc.retry_failed()}


@app.post("/api/tamper/{order_id}")
def tamper(order_id: str) -> dict:
    if not svc.tamper(order_id):
        raise HTTPException(404, "no revenue entry for that order")
    return {"tampered": order_id}


@app.post("/api/reconcile")
def reconcile(repair: bool = False) -> dict:
    return {"issues": svc.reconcile(repair=repair), "repaired": repair}


@app.post("/api/reset")
def reset() -> dict:
    svc.reset()
    return {"ok": True}


@app.get("/api/checks")
def checks() -> dict:
    results = selfcheck.run_all()
    return {"passed": sum(r["ok"] for r in results), "total": len(results), "results": results}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
