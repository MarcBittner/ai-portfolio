from __future__ import annotations

from dataclasses import asdict
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from . import design, poc

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="GPU fabric PoC bench")


class Criteria(BaseModel):
    allreduce_min: float = Field(0.90, ge=0, le=1)
    alltoall_min: float = Field(0.80, ge=0, le=1)
    failure_min: float = Field(0.85, ge=0, le=1)
    drops_max_mb: float = Field(0.0, ge=0)
    pause_max_pct: float = Field(40.0, ge=0, le=100)


class Run(BaseModel):
    gpus: int = Field(512, ge=16, le=2048)
    nic_gbps: int = Field(400, ge=100, le=1600)
    radix: int = Field(64, ge=16, le=256)
    oversubscription: float = Field(1.0, ge=1, le=7)
    cable_m: int = Field(100, ge=1, le=2000)
    buffer_mb: int = Field(64, ge=8, le=512)
    criteria: Criteria = Criteria()

    def requirement(self) -> design.Requirement:
        return design.Requirement(self.gpus, self.nic_gbps, self.radix, self.oversubscription, self.cable_m,
                                  self.buffer_mb)


def _run(body: Run) -> dict:
    try:
        return poc.run(body.requirement(), body.criteria.model_dump())
    except design.DesignError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/scenarios")
def scenarios() -> dict:
    return {k: {"name": v["name"], "ask": v["ask"], "requirement": asdict(v["req"])}
            for k, v in poc.SCENARIOS.items()}


@app.post("/api/run")
def run(body: Run) -> dict:
    return _run(body)


@app.post("/api/report", response_class=PlainTextResponse)
def report(body: Run) -> str:
    return poc.report_markdown(_run(body))


@app.post("/api/config")
def config(body: Run) -> dict:
    req = body.requirement()
    try:
        return design.switch_config(req, design.size(req))
    except design.DesignError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
