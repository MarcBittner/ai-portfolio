from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import live, llm
from .checker import check, summarize
from .data import members
from .gate import checker_audit, gate, run_writer
from .writers import PRODUCTION_DEFAULT, WRITERS

app = FastAPI(title="biomarker-report-fact-gate", version="0.1.0")
STATIC = Path(__file__).parent / "static"
_state: dict[str, str] = {"production": PRODUCTION_DEFAULT}


def _visitor(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (req.client.host if req.client else "")


def _writer(w: str) -> str:
    if w not in WRITERS:
        raise HTTPException(404, f"unknown writer {w}")
    return w


def _member(m: str) -> dict[str, Any]:
    mem = members().get(m)
    if mem is None:
        raise HTTPException(404, "unknown member")
    return mem


class WriterReq(BaseModel):
    writer: str


class MemberReq(BaseModel):
    member: str


class CheckReq(BaseModel):
    member: str
    text: str


@app.get("/health")
def health() -> dict[str, Any]:
    return {"ok": True, "llm_gateway": llm.enabled()}


@app.get("/api/overview")
def overview() -> dict[str, Any]:
    return {"production": _state["production"], "llm_gateway": llm.enabled(), "audit": checker_audit(),
            "writers": [{"id": w.id, "summary": w.summary} for w in WRITERS.values()],
            "members": [{"id": k, "label": v["label"], "panel": list(v["panel"].values())} for k, v in members().items()]}


@app.post("/api/eval")
def eval_ep(req: WriterReq) -> dict[str, Any]:
    return run_writer(_writer(req.writer))


@app.post("/api/gate")
def gate_ep(req: WriterReq) -> dict[str, Any]:
    return gate(_writer(req.writer))


@app.post("/api/promote")
def promote_ep(req: WriterReq) -> Any:
    out = gate(_writer(req.writer))
    if out["allowed"]:
        _state["production"] = req.writer
    else:
        raise HTTPException(409, out["reason"])
    return {**out, "production": _state["production"]}


@app.post("/api/reset")
def reset_ep() -> dict[str, str]:
    _state["production"] = PRODUCTION_DEFAULT
    return _state


@app.post("/api/check")
def check_ep(req: CheckReq) -> dict[str, Any]:
    found = check(req.text, _member(req.member)["panel"])
    return {"findings": found, "counts": summarize(found), "pass": not found}


@app.post("/api/live")
def live_ep(req: MemberReq, request: Request) -> dict[str, Any]:
    _member(req.member)
    return live.run(req.member, _visitor(request))


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
