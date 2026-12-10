from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import evidence, llm
from .controls import BY_ID, CONTROLS
from .plan import PlanError
from .samples import SAMPLES

STATIC = Path(__file__).parent / "static"
MAX_BODY = 500_000

app = FastAPI(title="cloud-baseline-evidence-checker", docs_url=None, redoc_url=None)


class CheckIn(BaseModel):
    plan: dict
    exceptions: list[dict] = Field(default_factory=list, max_length=100)
    previous: list[str] | None = Field(default=None, max_length=2000)


class VerifyIn(BaseModel):
    records: list[dict] = Field(max_length=5000)


class ExplainIn(BaseModel):
    plan: dict
    control: str
    resource: str


@app.middleware("http")
async def _limit_body(request: Request, call_next):
    length = request.headers.get("content-length", "0")
    if not length.isdigit() or int(length) > MAX_BODY:
        return JSONResponse({"detail": "request too large"}, status_code=413)
    return await call_next(request)


@app.get("/health")
def health():
    return {"status": "ok", "controls": len(CONTROLS), "llm_gateway": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/controls")
def controls():
    return [{"id": c.id, "family": c.family, "title": c.title, "expected": c.expected, "nist_800_53": c.nist,
             "resource_types": c.types} for c in CONTROLS]


@app.get("/api/sample/{name}")
def sample(name: str):
    if name not in SAMPLES:
        raise HTTPException(404, "unknown sample")
    return SAMPLES[name]()


def _run(**kwargs) -> dict:
    try:
        return evidence.run(**kwargs)
    except (PlanError, evidence.ExceptionRefused) as err:
        raise HTTPException(422, str(err)) from err


@app.post("/api/check")
def check(body: CheckIn):
    return _run(doc=body.plan, exceptions=body.exceptions, previous=body.previous)


@app.post("/api/verify")
def verify(body: VerifyIn):
    return evidence.verify(body.records)


@app.post("/api/explain")
def explain(body: ExplainIn, request: Request):
    report = _run(doc=body.plan)
    record = next((r for r in report["records"] if r["control"] == body.control and r["resource"] == body.resource), None)
    if record is None or record["result"] == "pass":
        raise HTTPException(404, "no failed check with that control and resource")
    visitor = request.headers.get("x-forwarded-for", request.client.host if request.client else "").split(",")[0].strip()
    out = llm.explain(BY_ID[body.control].title, body.resource, record["expected"], record["observed"], visitor)
    return {"text": out.text, "tier": out.tier, "label": out.label}
