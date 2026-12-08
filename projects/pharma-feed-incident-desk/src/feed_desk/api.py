from __future__ import annotations

import threading
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import __version__, ai, evaluate, history
from .llm import gateway_url
from .samples import SAMPLES
from .spec import FEEDS
from .triage import triage

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="pharma-feed-incident-desk", version=__version__)
INCIDENTS: list[dict] = []
SOURCE = {"pharmacy_dispense": "Pharmacy", "hub_referral": "Hub", "payer_claims": "Payer"}


def _warm() -> None:
    """Identical guided prompts are cached by the gateway; replaying them once makes the first clicks instant."""
    for i, smp in enumerate(SAMPLES):
        t = triage(smp["feed"], smp["tier"], smp["text"])
        ai.customer_update(t, f"warmup-{i}")
        ai.rca_note(t, f"warmup-{i}")


@app.on_event("startup")
def _startup() -> None:
    if gateway_url():
        threading.Thread(target=_warm, daemon=True).start()


class FeedReq(BaseModel):
    feed: str
    tier: str = "standard"
    text: str = Field(default="", max_length=20000)


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


@app.get("/health")
def health():
    return {"ok": True, "version": __version__}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/samples")
def samples():
    return SAMPLES


@app.post("/api/validate")
def validate_feed(req: FeedReq):
    if req.feed not in FEEDS or req.tier not in ("standard", "premier"):
        return JSONResponse({"detail": "unknown feed or tier"}, status_code=422)
    t = triage(req.feed, req.tier, req.text)
    t["id"] = f"INC-{len(INCIDENTS) + 1:03d}"
    if t["cause"] != "clean":
        del INCIDENTS[:-200]
        INCIDENTS.append({"source": SOURCE[req.feed] + " (this session)", "cause": t["cause"], "priority": t["priority"]})
    return t


@app.post("/api/narrate")
def narrate(req: FeedReq, request: Request):
    if req.feed not in FEEDS or req.tier not in ("standard", "premier"):
        return JSONResponse({"detail": "unknown feed or tier"}, status_code=422)
    t = triage(req.feed, req.tier, req.text)
    v = _visitor(request)
    return {"customer_update": ai.customer_update(t, v), "rca": ai.rca_note(t, v)}


@app.get("/api/metrics")
def metrics():
    return history.metrics(INCIDENTS)


@app.get("/api/eval")
def eval_run():
    return evaluate.run()


@app.post("/api/reset")
def reset():
    INCIDENTS.clear()
    return {"ok": True}
