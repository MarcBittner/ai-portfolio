"""Serves the built page and writes the messages. The plan itself is worked out in the browser."""
import os
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from starlette.exceptions import HTTPException

from . import drafts

WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
# Only a written date gets through, so nobody can slip an instruction to the model into it.
Day = Annotated[str, StringConstraints(pattern=r"^[A-Z][a-z]{5,8} \d{1,2} [A-Z][a-z]{2,8}$")]


class Ask(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["approval", "call", "signOff", "question", "borrow", "catchUp", "held"]
    hours: float | None = Field(None, ge=0, le=20)
    changed: bool = False
    by: Day
    send: Day
    until: Day


app = FastAPI(title="Ambassador week planner")


@app.exception_handler(RequestValidationError)
async def bad_request(_: Request, __: RequestValidationError):
    return JSONResponse({"error": "The request was not understood."}, 422)


@app.exception_handler(HTTPException)
async def lost(request: Request, error: HTTPException):
    path = request.url.path
    if error.status_code == 404 and request.method == "GET" and path != "/" and not path.startswith(("/api", "/assets")):
        return RedirectResponse("/")
    return JSONResponse({"error": "There is nothing at this address."}, error.status_code, error.headers)


@app.middleware("http")
async def fresh(request: Request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/api"):
        response.headers["Cache-Control"] = "no-store"
    elif not request.url.path.startswith("/assets"):
        response.headers["Cache-Control"] = "no-cache"
    return response


@app.get("/health")
def health():
    return {"ok": True}


@app.post("/api/draft")
def draft(ask: Ask):
    return drafts.write(ask.kind, ask.hours, ask.changed, ask.by, ask.send, ask.until)


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
