"""FastAPI service. State is in memory; samples are fixed."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from strangler import __version__, cfml, evaluate, llm, narrate, plan, port
from strangler.samples import MODULES, SCHEMA

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="legacy-cfml-strangler-planner", version=__version__)
_eval: dict = {}


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


class ModuleReq(BaseModel):
    module: str
    source: str | None = Field(default=None, max_length=6000)


class PlanReq(BaseModel):
    multiple: float = Field(default=6, ge=1, le=20)
    nodes: int = Field(default=6, ge=1, le=100)
    per_node: float = Field(default=40, gt=0, le=1000)
    start: date = date(2026, 12, 8)


def _src(req: ModuleReq) -> tuple[str, str]:
    if req.source and req.source.strip():
        return "pasted.cfm", req.source
    if req.module not in MODULES:
        raise HTTPException(404, f"unknown module {req.module!r}")
    return req.module, MODULES[req.module]["source"]


def _built(req: ModuleReq) -> dict:
    name, src = _src(req)
    try:
        return port.build(name, src)
    except port.Unportable as exc:
        raise HTTPException(409, str(exc)) from exc


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "modules": len(MODULES), "gateway": llm.configured()}


@app.get("/api/modules")
def modules() -> list[dict]:
    return [{"id": k, "title": m["title"], "blurb": m["blurb"], "baseline_rps": m["baseline_rps"],
             "source": m["source"]} for k, m in MODULES.items()]


@app.get("/api/schema")
def schema() -> dict:
    return SCHEMA


@app.post("/api/scan")
def scan(req: ModuleReq) -> dict:
    return cfml.scan(_src(req)[1])


@app.post("/api/port")
def port_det(req: ModuleReq) -> dict:
    return _built(req)


@app.post("/api/port/model")
def port_model(req: ModuleReq, request: Request) -> dict:
    return port.model_handler(_built(req), _visitor(request))


@app.post("/api/plan")
def make_plan(req: PlanReq) -> dict:
    return plan.build(req.multiple, req.nodes, req.per_node, req.start)


@app.post("/api/plan/note")
def plan_note(req: PlanReq, request: Request) -> dict:
    p = plan.build(req.multiple, req.nodes, req.per_node, req.start)
    facts, ids, det = narrate.note_facts(p)
    return narrate.narrate(narrate.NOTE_SYSTEM, facts, ids, det, _visitor(request), must=(ids[0],))


@app.get("/api/eval")
def eval_report() -> dict:
    if not _eval:
        rep = evaluate.evaluate()
        _eval.update(rep, table=evaluate.table(rep))
    return _eval


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
