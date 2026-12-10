from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from launch import __version__, answers, llm, tenant

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Single-tenant launch review", version=__version__)


class Settings(BaseModel):
    name: str = Field(pattern=r"^[a-z0-9-]{1,30}$")
    region: str = Field(pattern=r"^[a-z0-9-]{1,20}$")
    standby_region: str = Field(pattern=r"^[a-z0-9-]{0,20}$")
    own_kms_key: bool
    public_db: bool
    sso_required: bool
    standing_admin: bool
    audit_log_days: int = Field(ge=1, le=3650)
    backup_every_min: int = Field(ge=1, le=1440)
    restore_tested: bool
    restore_min: int = Field(ge=1, le=2880)


class AssessReq(BaseModel):
    settings: Settings


class AnswerReq(BaseModel):
    settings: Settings
    question: str
    use_model: bool = False


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "gateway": llm.configured()}


@app.get("/api/tenants")
def tenants() -> dict:
    return {"tenants": tenant.TENANTS, "targets": tenant.FIXED,
            "questions": {k: v["text"] for k, v in answers.QUESTIONS.items()},
            "overclaims": [{"id": b["id"], "title": b["title"]} for b in answers.OVERCLAIMS]}


@app.post("/api/assess")
def assess(req: AssessReq) -> dict:
    return tenant.assess(req.settings.model_dump())


@app.post("/api/fix")
def fix(req: AssessReq) -> dict:
    s = tenant.fixed(req.settings.model_dump())
    return {"settings": s} | tenant.assess(s)


@app.post("/api/answer")
def answer(req: AnswerReq, request: Request) -> dict:
    if req.question not in answers.QUESTIONS:
        raise HTTPException(404, "unknown question")
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip() or (request.client.host if request.client else "")
    return answers.answer(req.settings.model_dump(), req.question, req.use_model, visitor)


@app.post("/api/overclaim/{oid}")
def overclaim(oid: str) -> dict:
    if oid not in {b["id"] for b in answers.OVERCLAIMS}:
        raise HTTPException(404, "unknown example")
    return answers.try_overclaim(oid)


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
