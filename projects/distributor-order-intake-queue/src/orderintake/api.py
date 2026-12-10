import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import intake, queue

app = FastAPI(title="distributor-order-intake-queue")
PAGE = Path(__file__).parent / "static" / "index.html"
# A simulation is CPU-bound; the host is small, so only two run at once.
SIM_SLOTS = threading.BoundedSemaphore(2)


class OrderIn(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    use_model: bool = True


class SurgeIn(BaseModel):
    burst: int = Field(400, ge=0, le=800)
    workers: int = Field(8, ge=2, le=32)
    fair: bool = True
    idempotent: bool = True
    erp_error_pct: int = Field(10, ge=0, le=40)
    crash_pct: int = Field(3, ge=0, le=10)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def page():
    return FileResponse(PAGE)


@app.get("/api/samples")
def samples():
    return intake.SAMPLES


@app.post("/api/order")
def order(body: OrderIn, request: Request):
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    return intake.read_order(body.text, body.use_model, visitor)


@app.post("/api/surge")
def surge(body: SurgeIn):
    if not SIM_SLOTS.acquire(timeout=20):
        raise HTTPException(503, "busy, try again")
    try:
        return queue.run(**body.model_dump())
    finally:
        SIM_SLOTS.release()
