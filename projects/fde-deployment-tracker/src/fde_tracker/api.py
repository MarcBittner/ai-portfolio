from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import llm
from .data import CUSTOMERS, customer_summary, get_customer
from .diagnose import diagnose, narrate
from .drift import detect
from .evaluate import run as run_eval
from .extract import grounded, propose_with_model
from .integrate import build_artifact, validate
from .plan import build_plan
from .playbook import gaps, mine

app = FastAPI(title="fde-deployment-tracker", version="0.1.0")
STATIC = Path(__file__).parent / "static"


def _visitor(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (req.client.host if req.client else "")


def _customer(cid: str) -> dict[str, Any]:
    try:
        return get_customer(cid)
    except KeyError:
        raise HTTPException(404, f"unknown customer {cid}") from None


class CustomerReq(BaseModel):
    customer: str
    use_llm: bool = False


class DiagnoseReq(BaseModel):
    customer: str = "cinder"
    log: str | None = Field(default=None, max_length=8000)
    use_llm: bool = False


@app.get("/health")
def health() -> dict[str, Any]:
    return {"ok": True, "llm_gateway": llm.enabled()}


@app.get("/api/customers")
def customers() -> list[dict[str, Any]]:
    return [customer_summary(c) for c in CUSTOMERS.values()]


@app.get("/api/customers/{cid}")
def customer(cid: str) -> dict[str, Any]:
    c = _customer(cid)
    return {k: c[k] for k in ("id", "name", "tagline", "notes", "baseline", "done", "deployed")} | {
        "sample_count": len(c["samples"]), "first_sample": c["samples"][0]}


@app.post("/api/analyze")
def analyze(req: CustomerReq, request: Request) -> dict[str, Any]:
    c = _customer(req.customer)
    plan = build_plan(c)
    model = {"source": llm.source_label(None), "added": 0}
    if req.use_llm and llm.enabled():
        try:
            extra, src = propose_with_model(c["notes"], plan["items"], _visitor(request))
        except llm.LimitReached:
            extra, src = [], "offline rules (free model limit reached)"
        extra = [i for i in extra if grounded(i, c["notes"])]
        if extra:
            plan = build_plan(c, plan["items"] + extra)
        model = {"source": src, "added": len(extra)}
    return {**plan, "model": model, "gaps": gaps(c["id"]), "drift": detect(c)}


@app.post("/api/generate")
def generate(req: CustomerReq) -> dict[str, Any]:
    c = _customer(req.customer)
    art = build_artifact(c)
    result = validate(c, art)
    return {"artifact": art if result["ready"] else None, "draft": art, "validation": result,
            "status": "ready" if result["ready"] else "blocked"}


@app.post("/api/diagnose")
def diagnose_ep(req: DiagnoseReq, request: Request) -> dict[str, Any]:
    c = _customer(req.customer)
    log = req.log if req.log is not None else "\n".join(c["logs"]["webhook"])
    res = diagnose(log, c["notes"])
    try:
        note = narrate(res, _visitor(request)) if req.use_llm else {
            "text": f"{res['meaning']} {res['fix']}", "source": llm.source_label(None)}
    except llm.LimitReached:
        note = {"text": f"{res['meaning']} {res['fix']}", "source": "offline rules (free model limit reached)"}
    return {"log": log, **res, "explain": note}


@app.get("/api/playbooks")
def playbooks() -> dict[str, Any]:
    return mine()


@app.get("/api/eval")
def eval_ep() -> dict[str, Any]:
    return run_eval()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
