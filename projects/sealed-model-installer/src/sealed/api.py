from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import ask, evaluate, installer, report
from .environment import MAX_BYTES, EnvError, parse
from .scenarios import SCENARIOS

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="sealed-model-installer", docs_url=None, redoc_url=None)


class EnvIn(BaseModel):
    text: str = Field(max_length=MAX_BYTES)


class InstallIn(EnvIn):
    approver: str = Field(default="", max_length=80)
    plan_hash: str = Field(default="", max_length=64)


class VerifyIn(BaseModel):
    report: dict
    change: str = ""


class AskIn(BaseModel):
    report: dict
    question: str = Field(min_length=1, max_length=300)


@app.exception_handler(EnvError)
async def _bad(_: Request, exc: EnvError):
    return JSONResponse({"error": str(exc)}, status_code=422)


@app.exception_handler(installer.Blocked)
async def _blocked(_: Request, exc: installer.Blocked):
    return JSONResponse({"error": str(exc)}, status_code=409)


@app.middleware("http")
async def _limit_body(request: Request, call_next):
    if int(request.headers.get("content-length") or 0) > 200_000:
        return JSONResponse({"error": "request too large"}, status_code=413)
    return await call_next(request)


@app.get("/health")
def health():
    return {"status": "ok", "llm_gateway": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/scenarios")
def scenarios():
    return {"scenarios": [{"id": k, "title": s["title"], "text": s["text"]} for k, s in SCENARIOS.items()], "public_key": report.public_key()}


@app.post("/api/plan")
def plan(body: EnvIn):
    return installer.plan(parse(body.text))


@app.post("/api/seal")
def seal(body: EnvIn):
    import yaml

    return {"text": yaml.safe_dump(installer.apply_fixes(parse(body.text)).model_dump(), sort_keys=False, default_flow_style=None)}


@app.post("/api/install")
def install(body: InstallIn):
    env = parse(body.text)
    return report.build(env.partner, installer.install(env, body.approver, body.plan_hash))


@app.post("/api/verify")
def verify(body: VerifyIn):
    try:
        checked = report.tamper(body.report, body.change) if body.change else body.report
    except (ValueError, KeyError, TypeError, IndexError, AttributeError):
        raise HTTPException(422, "cannot apply that change to this report") from None
    return report.verify(checked, report.public_key())


@app.post("/api/ask")
def question(body: AskIn, request: Request):
    # answers come only from a report this server signed
    if not report.verify(body.report, report.public_key())["valid"]:
        raise HTTPException(409, "this report does not verify, so it is not answered from")
    visitor = request.headers.get("x-forwarded-for", request.client.host if request.client else "")
    return ask.answer(body.question, body.report, visitor.split(",")[0].strip())


@app.get("/api/eval")
def run_eval():
    return evaluate.run()
