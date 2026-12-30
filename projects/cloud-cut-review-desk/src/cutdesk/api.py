from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from . import core

app = FastAPI(title="Cloud cut review desk")


class Edit(BaseModel):
    model_config = ConfigDict(extra="forbid")
    peak: int = Field(ge=1, le=100)
    budget: int = Field(ge=0, le=100)


class Approval(BaseModel):
    by: str = Field(max_length=60)
    stamp: str = Field(max_length=20)


class Plan(BaseModel):
    growth: int = Field(0, ge=0, le=200)
    limit: int = Field(70, ge=40, le=90)
    agent_limit: int = Field(5000, ge=0, le=100000)
    services: dict[str, Edit] = Field({}, max_length=10)
    picked: list[str] = Field([], max_length=30)
    approvals: dict[str, Approval] = Field({}, max_length=30)


@app.exception_handler(core.Refused)
def refused(_: Request, e: core.Refused):
    return JSONResponse({"detail": str(e)}, status_code=422)


@app.exception_handler(RequestValidationError)
def invalid(_: Request, e: RequestValidationError):
    first = e.errors()[0]
    field = ".".join(str(p) for p in first["loc"][1:]) or "body"
    return JSONResponse({"detail": f"{field}: {first['msg']}."}, status_code=422)


@app.get("/")
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/health")
def health():
    return {"ok": True}


@app.post("/api/plan")
def plan(p: Plan):
    return core.evaluate(**p.model_dump())
