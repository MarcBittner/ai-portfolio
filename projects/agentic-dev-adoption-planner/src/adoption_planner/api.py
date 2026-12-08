from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import llm
from .adoption import assess
from .arch import plan
from .artifact import build
from .data import CUSTOMERS, customer_summary, get_customer
from .diagnose import diagnose, narrate
from .evaluate import run as run_eval
from .extract import narrate_architecture
from .patterns import mine

app = FastAPI(title="agentic-dev-adoption-planner", version="0.1.0")
STATIC = Path(__file__).parent / "static"
OFF = {"source": llm.source_label(None)}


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
    customer: str = "tern"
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
    return {k: c[k] for k in ("id", "name", "tagline", "notes", "teams")} | {"sessions": len(c["events"])}


@app.post("/api/analyze")
def analyze(req: CustomerReq, request: Request) -> dict[str, Any]:
    c = _customer(req.customer)
    p = plan(c)
    note = {"text": p["architecture"]["summary"], **OFF}
    if req.use_llm and llm.enabled():
        try:
            note = narrate_architecture(p["architecture"], c["name"], _visitor(request))
        except llm.LimitReached:
            note = {"text": p["architecture"]["summary"], "source": "offline rules (free model busy or at its limit)"}
    return {**p, "narrative": note}


@app.post("/api/generate")
def generate(req: CustomerReq) -> dict[str, Any]:
    b = build(_customer(req.customer))
    return {"status": b["status"], "terraform": b["terraform"], "validation": b["validation"]}


@app.post("/api/diagnose")
def diagnose_ep(req: DiagnoseReq, request: Request) -> dict[str, Any]:
    c = _customer(req.customer)
    log = req.log if req.log is not None else "\n".join(c["logs"])
    res = diagnose(log, c["notes"])
    fallback = {"text": f"{res['meaning']} {res['fix']}", **OFF}
    try:
        note = narrate(res, _visitor(request)) if req.use_llm and res["evidence"] else fallback
    except llm.LimitReached:
        note = {**fallback, "source": "offline rules (free model busy or at its limit)"}
    return {"log": log, **res, "explain": note}


@app.get("/api/adoption/{cid}")
def adoption(cid: str) -> dict[str, Any]:
    return assess(_customer(cid)["metrics"])


@app.get("/api/patterns")
def patterns() -> dict[str, Any]:
    return mine()


@app.get("/api/eval")
def eval_ep() -> dict[str, Any]:
    return run_eval()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
