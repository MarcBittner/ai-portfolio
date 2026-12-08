from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import capacity as cap
from . import data as d
from . import evaluate as ev
from . import headcount as hc
from . import llm
from . import uptime as up
from . import vendors as vd

STATIC = Path(__file__).parent / "static"
MAX_BODY = 4_000

app = FastAPI(title="platform-scale-planning-desk", docs_url=None, redoc_url=None)


class Draft(BaseModel):
    kind: str = Field(pattern="^(plan|vendor|support)$")
    growth: float = Field(default=8, ge=0, le=40)
    subject: str = Field(default="", max_length=30)


@app.middleware("http")
async def _limit_body(request: Request, call_next):
    if int(request.headers.get("content-length") or 0) > MAX_BODY:
        return JSONResponse({"error": "request too large"}, status_code=413)
    return await call_next(request)


def _visitor(request: Request) -> str:
    return (request.headers.get("x-forwarded-for") or (request.client.host if request.client else "")).split(",")[0].strip()


G = Query(8, ge=0, le=40)


@app.get("/health")
def health():
    return {"status": "ok", "llm_gateway": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/meta")
def meta():
    return {"scenarios": d.SCENARIOS, "vendors": [{"id": v["id"], "name": v["name"]} for v in d.VENDORS],
            "incidents": [{"id": i["id"], "service": i["service"], "minutes": i["minutes"], "detected_by": i["detected_by"]} for i in d.INCIDENTS],
            "team": d.TEAM}


@app.get("/api/capacity")
def capacity(g: float = G):
    return {"growth": g, "rows": cap.rows(g)}


@app.get("/api/plan")
def plan(g: float = G):
    return hc.plan(g)


@app.get("/api/vendors")
def vendors(g: float = G):
    return vd.project(g)


@app.get("/api/uptime")
def uptime():
    return {"services": up.services(), "process": up.process(), "incidents": d.INCIDENTS}


@app.post("/api/draft")
def draft(body: Draft, request: Request):
    if body.kind == "plan":
        fs, tpl = hc.facts(body.growth), hc.template(body.growth)
    elif body.kind == "vendor":
        if vd.vendor(body.growth, body.subject) is None:
            raise HTTPException(404, "unknown vendor")
        fs, tpl = vd.facts(body.growth, body.subject), vd.template(body.growth, body.subject)
    else:
        if up.incident(body.subject) is None:
            raise HTTPException(404, "unknown incident")
        fs, tpl = up.facts(body.subject), up.template(body.subject)
    out = llm.draft(body.kind, fs, tpl, _visitor(request))
    return {"text": out.text, "tier": out.tier, "label": out.label, "grounded": out.grounded, "reject_reason": out.reason, "facts": fs}


@app.get("/api/eval")
def run_eval():
    return ev.run()
