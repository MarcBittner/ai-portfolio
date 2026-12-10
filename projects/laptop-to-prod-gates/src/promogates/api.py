from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import engine, llm
from .evaluate import evaluate
from .samples import SAMPLES

STATIC = Path(__file__).parent / "static"
MAX_BODY = 40_000

app = FastAPI(title="laptop-to-prod-gates", docs_url=None, redoc_url=None)


class CheckIn(BaseModel):
    files: dict[str, str] = Field(max_length=20)
    target: str = "prod"


class PromoteIn(CheckIn):
    approver: str = Field(default="", max_length=60)


@app.middleware("http")
async def _limit_body(request: Request, call_next):
    length = request.headers.get("content-length")
    if request.method == "POST" and (not length or not length.isdigit() or int(length) > MAX_BODY):
        return JSONResponse({"error": "request too large"}, status_code=413)
    return await call_next(request)


@app.exception_handler(engine.BadFile)
async def _bad_file(_: Request, exc: engine.BadFile):
    return JSONResponse({"error": str(exc)}, status_code=422)


@app.get("/health")
def health():
    return {"status": "ok", "llm_gateway": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/samples")
def samples():
    return [{"id": key, "title": title, "files": build()} for key, (title, build) in SAMPLES.items()]


@app.post("/api/check")
def check(body: CheckIn):
    return engine.run(body.files, body.target)


@app.post("/api/explain")
def explain(body: CheckIn, request: Request):
    return llm.explain(engine.run(body.files, body.target), request.headers.get("x-visitor-id", "")[:64])


@app.post("/api/promote")
def promote(body: PromoteIn):
    return engine.promote(body.files, body.target, body.approver)


@app.get("/api/eval")
def eval_report():
    return evaluate()
