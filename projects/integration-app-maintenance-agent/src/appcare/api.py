from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field

from . import agent, evaluate, gate, llm, metrics
from .catalog import APPS, TICKETS, Ticket

app = FastAPI(title="integration-app-maintenance-agent", version="0.1.0")
STATIC = Path(__file__).parent / "static"


class When(BaseModel):
    model_config = ConfigDict(extra="forbid")
    path: str = Field(max_length=100)
    equals: str = Field(max_length=100)


class Manifest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    api_version: str = Field(max_length=20)
    scopes: list[str] = Field(max_length=10)
    verify_signature: bool
    secrets: list[str] = Field(max_length=4)
    map: dict[str, str] = Field(max_length=10)
    when: When | None
    dedupe_key: str = Field(max_length=100)
    batch_writes: bool
    cache_lookups: bool


def _ticket(tid: str) -> Ticket:
    if tid not in TICKETS:
        raise HTTPException(404, f"unknown ticket {tid}")
    return TICKETS[tid]


@app.get("/health")
def health() -> dict[str, Any]:
    return {"ok": True, "llm_gateway": llm.enabled()}


@app.get("/api/tickets")
def tickets() -> list[dict[str, Any]]:
    return [{"id": t.id, "app": APPS[t.app].name, "title": t.title, "notice": t.notice, "manifest": t.manifest,
             "new_sample": t.new_sample} for t in TICKETS.values()]


@app.post("/api/tickets/{tid}/repair")
def repair(tid: str) -> dict[str, Any]:
    return agent.repair(_ticket(tid))


@app.post("/api/tickets/{tid}/check")
def check(tid: str, manifest: Manifest) -> dict[str, Any]:
    t = _ticket(tid)
    m = manifest.model_dump()
    return {"result": gate.run(t, m), "diff": agent.diff(t.manifest, m)}


@app.post("/api/tickets/{tid}/model")
def model(tid: str, request: Request) -> dict[str, Any]:
    fwd = request.headers.get("x-forwarded-for", "")
    return agent.model_proposal(_ticket(tid), fwd.split(",")[0].strip())


@app.post("/api/tickets/{tid}/approve")
def approve(tid: str, manifest: Manifest) -> dict[str, Any]:
    verdict = gate.run(_ticket(tid), manifest.model_dump())["verdict"]
    if verdict == "BLOCKED":
        raise HTTPException(409, "a blocked change cannot be approved")
    if verdict == "PARTNER_REVIEW":
        raise HTTPException(409, "waiting for the partner's app review; an engineer cannot merge past it")
    return {"merged": tid}


@app.get("/api/catalog")
def catalog(merged: str = "") -> dict[str, Any]:
    return metrics.report(set(merged.split(",")))


@app.get("/api/runbook/{app_id}")
def runbook(app_id: str) -> dict[str, str]:
    if app_id not in APPS:
        raise HTTPException(404, "unknown app")
    return {"text": metrics.runbook(app_id)}


@app.get("/api/runbooks")
def runbooks() -> list[str]:
    return [metrics.runbook(a) for a in APPS]


@app.get("/api/eval")
def evaluation() -> dict[str, Any]:
    return evaluate.run()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
