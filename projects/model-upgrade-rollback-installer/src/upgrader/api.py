from __future__ import annotations

import os
import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import llm
from .evaluate import evaluate
from .sites import FAULTS, RELEASE, SITES
from .upgrade import preflight, run

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="model-upgrade-rollback-installer", docs_url=None, redoc_url=None)
# Each run builds a database of up to 60,000 patients; one at a time keeps a small container inside its memory.
RUNNING = threading.Lock()


class PlanIn(BaseModel):
    site: str = Field(max_length=20)
    fault: str = Field(default="none", max_length=20)


class UpgradeIn(PlanIn):
    unit_map: bool = False
    approver: str = Field(default="", max_length=60)


def _check(body: PlanIn) -> None:
    if body.site not in SITES or body.fault not in FAULTS:
        raise HTTPException(404, "unknown environment or fault")


def _run(body: UpgradeIn) -> dict:
    _check(body)
    try:
        with RUNNING:
            return run(body.site, body.fault, body.unit_map, body.approver)
    except PermissionError as exc:
        raise HTTPException(409, f"refused: {exc}") from exc


@app.middleware("http")
async def _limit_body(request: Request, call_next):
    if int(request.headers.get("content-length") or 0) > 2000:
        return JSONResponse({"error": "request too large"}, status_code=413)
    return await call_next(request)


@app.get("/health")
def health():
    return {"status": "ok", "llm_gateway": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/sites")
def sites():
    return {"release": RELEASE["version"], "migration": RELEASE["migration"], "faults": FAULTS,
            "sites": [{"id": k, **v} for k, v in SITES.items()]}


@app.post("/api/preflight")
def plan(body: PlanIn):
    _check(body)
    return {"checks": preflight(body.site, body.fault)}


@app.post("/api/upgrade")
def upgrade(body: UpgradeIn):
    return _run(body)


@app.post("/api/note")
def note(body: UpgradeIn, request: Request):
    visitor = request.headers.get("x-forwarded-for", request.client.host if request.client else "").split(",")[0].strip()
    return llm.note(_run(body), visitor)


@app.get("/api/eval")
def run_eval():
    with RUNNING:
        return evaluate()
