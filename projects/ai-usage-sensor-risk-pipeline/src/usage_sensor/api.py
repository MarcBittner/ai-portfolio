from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import coach, llm
from .data import APPS, SAMPLES, TENANTS
from .evaluate import run as run_eval
from .pipeline import Pipeline, bench

app = FastAPI(title="ai-usage-sensor-risk-pipeline", version="0.1.0")
STATIC = Path(__file__).parent / "static"
PIPE = Pipeline()


class Event(BaseModel):
    id: str = Field(default="x", max_length=40)
    tenant: str = Field(max_length=20)
    user: str = Field(default="u-demo", max_length=30)
    surface: str = Field(default="browser", pattern="^(browser|desktop)$")
    action: str = Field(default="prompt", pattern="^(visit|prompt|paste|upload)$")
    host: str = Field(default="", max_length=120)
    process: str = Field(default="", max_length=60)
    path: str = Field(default="", max_length=120)
    title: str = Field(default="", max_length=120)
    shape: list[str] = Field(default_factory=list, max_length=12)
    text: str = Field(default="", max_length=600)
    use_llm: bool = False


def _visitor(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (req.client.host if req.client else "")


def _tenant(t: str) -> str:
    if t not in TENANTS:
        raise HTTPException(404, "unknown tenant")
    return t


@app.get("/health")
def health() -> dict[str, Any]:
    return {"ok": True, "llm_gateway": llm.enabled()}


@app.get("/api/setup")
def setup() -> dict[str, Any]:
    return {"tenants": {k: {"name": v["name"], "sanctioned": [APPS[a]["name"] for a in
                                                               v["sanctioned"]],
                            "coach_at": v["coach_at"], "block_at": v["block_at"]}
                        for k, v in TENANTS.items()},
            "samples": [{k: v for k, v in e.items()} for e in SAMPLES]}


@app.post("/api/event")
def event(e: Event, request: Request) -> dict[str, Any]:
    _tenant(e.tenant)
    return PIPE.ingest(e.model_dump(exclude={"use_llm"}), e.use_llm, _visitor(request))


@app.post("/api/coach")
def coach_ep(e: Event, request: Request) -> dict[str, Any]:
    _tenant(e.tenant)
    d = Pipeline().ingest(e.model_dump(exclude={"use_llm"}))
    name = APPS[d["app"]]["name"] if d["app"] else (e.host or "this AI tool")
    forbidden = [e.text[:12]] if e.text else []
    return {"decision": d["decision"], **coach.polish(d, name, forbidden, _visitor(request))}


@app.get("/api/tenant/{tenant}")
def tenant_view(tenant: str) -> dict[str, Any]:
    _tenant(tenant)
    return {**PIPE.risk_picture(tenant), "recent": PIPE.stores[tenant].decisions[-8:][::-1]}


@app.post("/api/reset")
def reset() -> dict[str, bool]:
    PIPE.reset()
    return {"ok": True}


@app.get("/api/bench")
def bench_ep(n: int = 3000) -> dict[str, Any]:
    return bench(SAMPLES, max(100, min(n, 20000)))


@app.get("/api/eval")
def eval_ep() -> dict[str, Any]:
    return run_eval()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
