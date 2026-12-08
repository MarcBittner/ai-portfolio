from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import explain, llm
from .data import CUSTOMERS, summary
from .evaluate import run as run_eval
from .pipeline import run as run_pipeline

app = FastAPI(title="agent-deploy-delivery-console", version="0.1.0")
STATIC = Path(__file__).parent / "static"


def _visitor(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (req.client.host if req.client else "")


class State(BaseModel):
    hints: list[str] = Field(default_factory=list, max_length=6)
    patches: list[str] = Field(default_factory=list, max_length=4)
    approved_by: str = Field(default="", max_length=60)
    approved_hash: str = Field(default="", max_length=32)


class OutcomeReq(State):
    customer: str
    use_llm: bool = False


class PortfolioReq(BaseModel):
    states: dict[str, State] = Field(default_factory=dict)


def _run(cid: str, s: State) -> dict[str, Any]:
    if cid not in CUSTOMERS:
        raise HTTPException(404, f"unknown customer {cid}")
    return run_pipeline(cid, [h[:200] for h in s.hints], s.patches, s.approved_by, s.approved_hash)


@app.get("/health")
def health() -> dict[str, Any]:
    return {"ok": True, "llm_gateway": llm.enabled()}


@app.get("/api/customers")
def customers() -> list[dict[str, Any]]:
    return [summary(c) for c in CUSTOMERS.values()]


@app.get("/api/customers/{cid}")
def customer(cid: str) -> dict[str, Any]:
    if cid not in CUSTOMERS:
        raise HTTPException(404, f"unknown customer {cid}")
    c = CUSTOMERS[cid]
    return {**summary(c), "notes": c["notes"], "repo": c["repo"]}


@app.post("/api/outcome")
def outcome(req: OutcomeReq, request: Request) -> dict[str, Any]:
    r = _run(req.customer, req)
    v = _visitor(request)
    r["update"] = explain.customer_update(r, v, req.use_llm)
    if r["smoke"] and r["smoke"]["diagnosis"]:
        r["smoke"]["explain"] = explain.explain_diagnosis(r["smoke"]["diagnosis"], v, req.use_llm)
    return r


@app.post("/api/suggest-hint")
def suggest_hint(req: OutcomeReq, request: Request) -> dict[str, Any]:
    r = _run(req.customer, req)
    if not r["implement"]["stuck"]:
        raise HTTPException(409, "the agent is not stuck")
    return explain.suggest_hint(r["implement"]["stuck"], _visitor(request), req.use_llm)


@app.post("/api/portfolio")
def portfolio(req: PortfolioReq) -> list[dict[str, Any]]:
    rows = []
    for cid in CUSTOMERS:
        r = _run(cid, req.states.get(cid, State()))
        rows.append({"id": cid, "name": r["customer"]["name"], "tagline": r["customer"]["tagline"],
                     "status": r["status"], "stages": r["stages"], "region": r["facts"]["region"]})
    return rows


@app.get("/api/eval")
def eval_ep() -> dict[str, Any]:
    return run_eval()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
