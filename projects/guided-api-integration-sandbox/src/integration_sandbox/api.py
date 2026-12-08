from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import llm
from .data import CUSTOMERS, WORKERS
from .diagnose import diagnose, narrate, validate_log
from .evaluate import run as run_eval
from .hris import map_worker
from .plan import build_plan, kickoff_note
from .sandbox import MODES, Store

app = FastAPI(title="guided-api-integration-sandbox", version="0.1.0")
STATIC = Path(__file__).parent / "static"
STORE = Store()


def _visitor(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (req.client.host if req.client else "")


def _customer(cid: str) -> dict[str, Any]:
    if cid not in CUSTOMERS:
        raise HTTPException(404, f"unknown customer {cid}")
    return CUSTOMERS[cid]


class PlanReq(BaseModel):
    customer: str
    use_llm: bool = False


class RunReq(BaseModel):
    customer: str
    mode: str = "stale_secret"


class DiagReq(BaseModel):
    run_id: str | None = None
    log: list[dict[str, Any]] | None = None
    use_llm: bool = False


class QueryReq(BaseModel):
    run_id: str
    sql: str = Field(max_length=600)


@app.get("/health")
def health() -> dict[str, Any]:
    return {"ok": True, "llm_gateway": llm.enabled()}


@app.get("/api/customers")
def customers() -> list[dict[str, Any]]:
    return [{k: c[k] for k in ("id", "name", "tagline", "flow", "volume", "notes")} for c in CUSTOMERS.values()]


@app.get("/api/modes")
def modes() -> dict[str, str]:
    return MODES


@app.post("/api/plan")
def plan(req: PlanReq, request: Request) -> dict[str, Any]:
    c = _customer(req.customer)
    p = build_plan(c)
    try:
        note = kickoff_note(c, p, _visitor(request), req.use_llm)
    except llm.LimitReached:
        note = {**kickoff_note(c, p), "source": "offline rules (free model limit reached)"}
    return {**p, "notes": c["notes"], "note": note}


@app.get("/api/map/{cid}")
def mapping(cid: str) -> dict[str, Any]:
    c = _customer(cid)
    own = c["workers"]
    return {"records": [{"key": k, "record": WORKERS[k], **map_worker(WORKERS[k], c["packages"] if k in own else None)}
                        for k in WORKERS]}


@app.post("/api/run")
def run(req: RunReq) -> dict[str, Any]:
    _customer(req.customer)
    if req.mode not in MODES:
        raise HTTPException(404, f"unknown mode {req.mode}")
    r = STORE.run(req.customer, req.mode)
    return r.summary()


@app.post("/api/diagnose")
def diagnose_ep(req: DiagReq, request: Request) -> dict[str, Any]:
    if req.log is not None:
        try:
            rows = validate_log(req.log)
        except ValueError as e:
            raise HTTPException(422, str(e)) from e
    elif req.run_id:
        try:
            rows = STORE.get(req.run_id).deliveries
        except KeyError:
            raise HTTPException(404, "run expired; run the sandbox again") from None
    else:
        raise HTTPException(422, "give a run_id or a log")
    res = diagnose(rows)
    try:
        note = narrate(res, _visitor(request)) if req.use_llm else {
            "text": " ".join(f"{f['meaning']} {f['fix']}" for f in res["findings"][:2]) or res["summary"],
            "source": llm.source_label(None)}
    except llm.LimitReached:
        note = {"text": res["summary"], "source": "offline rules (free model limit reached)"}
    return {**res, "explain": note}


@app.post("/api/query")
def query(req: QueryReq) -> dict[str, Any]:
    try:
        return STORE.get(req.run_id).query(req.sql)
    except KeyError:
        raise HTTPException(404, "run expired; run the sandbox again") from None
    except ValueError as e:
        raise HTTPException(422, str(e)) from e


@app.get("/api/eval")
def eval_ep() -> dict[str, Any]:
    return run_eval()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
