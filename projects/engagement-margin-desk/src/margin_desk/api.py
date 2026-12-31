from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from .data import ENGAGEMENTS
from .engine import Refused, review

app = FastAPI(title="Engagement margin desk", docs_url=None, redoc_url=None, openapi_url=None)
PAGE = Path(__file__).parent / "static" / "index.html"


class Action(BaseModel):
    do: Literal["add", "notice", "order", "approve", "decline", "criteria", "signoff", "timecards"]
    item: str = Field(default="", max_length=8)
    what: str = Field(default="", max_length=120)
    hours: int = Field(default=0, ge=0, le=2000)


class Body(BaseModel):
    engagement: Literal["m365", "azure", "network"]
    actions: list[Action] = Field(default=[], max_length=60)


@app.exception_handler(RequestValidationError)
def bad_input(_: Request, exc: RequestValidationError):
    first = exc.errors()[0]
    where = str(first["loc"][-1]) if len(first["loc"]) > 1 else "request"
    return JSONResponse({"detail": f"{where}: {first['msg']}"}, 422)


@app.exception_handler(Refused)
def refused(_: Request, exc: Refused):
    return JSONResponse({"detail": str(exc)}, 409)


@app.get("/")
def page():
    return FileResponse(PAGE)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/engagements")
def engagements():
    return {key: e["name"] for key, e in ENGAGEMENTS.items()}


@app.post("/api/review")
def post_review(body: Body):
    return review(body.engagement, [a.model_dump() for a in body.actions])
