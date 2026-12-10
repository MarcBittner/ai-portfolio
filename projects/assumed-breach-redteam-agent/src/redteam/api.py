from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from redteam import __version__, engine, estate, llm, report, roe
from redteam.detections import PROPOSED
from redteam.evaluate import evaluate

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="assumed-breach-redteam-agent", version=__version__)


class RunReq(BaseModel):
    fixes: list[str] = Field(default_factory=list, max_length=20)
    rules: list[str] = Field(default_factory=list, max_length=20)
    approved: bool = False
    kill_after: int | None = Field(default=None, ge=0, le=50)


class Alert(BaseModel):
    source_ip: str = Field(max_length=64)
    event: str = Field(max_length=64)


def _run(req: RunReq) -> dict:
    return engine.run(set(req.fixes), req.approved, set(req.rules), req.kill_after)


@app.get("/health")
def health():
    return {"ok": True, "version": __version__, "gateway": bool(llm.gateway_url())}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/engagement")
def engagement():
    return {"roe": roe.describe(), "fixes": estate.FIXES, "proposed_rules": PROPOSED,
            "breakers": engine.chain_breakers()}


@app.post("/api/run")
def run(req: RunReq):
    return _run(req)


@app.post("/api/report")
def write_report(req: RunReq, request: Request):
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    return report.write(_run(req), visitor)


@app.post("/api/deconflict")
def deconflict(alert: Alert):
    return engine.deconflict(alert.source_ip, alert.event)


@app.get("/api/eval")
def eval_table():
    return evaluate()
