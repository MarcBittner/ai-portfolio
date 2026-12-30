from datetime import date
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from .data import SAMPLE
from .engine import EXTRA, review

app = FastAPI(title="Green status check", docs_url=None, redoc_url=None, openapi_url=None)
PAGE = Path(__file__).parent / "static" / "index.html"


class Milestone(BaseModel):
    id: str = Field(min_length=1, max_length=8)
    name: str = Field(min_length=1, max_length=80)
    owner: str = Field(max_length=40)
    due: date
    forecast: date
    says: Literal["green", "amber", "red"]
    done: int = Field(ge=0, le=100)
    tests: Literal["pass", "fail", "none"]
    signoff: bool
    used: int = Field(ge=0, le=9999)
    est: int = Field(ge=1, le=9999)
    sow: str = Field(max_length=8)
    after: str = Field(default="", max_length=8)


class Engagement(BaseModel):
    today: date
    sow: dict[str, str] = Field(max_length=20)
    milestones: list[Milestone] = Field(min_length=1, max_length=30)
    extra: list[str] = Field(default=[], max_length=len(EXTRA))


@app.exception_handler(RequestValidationError)
def bad_input(_: Request, exc: RequestValidationError):
    first = exc.errors()[0]
    where = [str(p) for p in first["loc"][1:]]
    if where[:1] == ["milestones"] and len(where) > 2:
        where = [f"milestone {int(where[1]) + 1}", *where[2:]]
    return JSONResponse({"detail": f"{' '.join(where) or 'request'}: {first['msg']}"}, 422)


@app.get("/")
def page():
    return FileResponse(PAGE)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/sample")
def sample():
    return {**SAMPLE, "extra_checks": EXTRA}


@app.post("/api/review")
def post_review(body: Engagement):
    return review(body.today, body.sow, [m.model_dump() for m in body.milestones], body.extra)
