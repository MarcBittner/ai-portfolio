"""The page and its three calls. Nothing is kept between requests, so visitors cannot affect each other."""

from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import cases, gates, record, runs

STATIC = Path(__file__).parent / "static"
MAX_BODY = 40_000

app = FastAPI(title="Child place share gates")


class Switches(BaseModel):
    tools: bool = True
    right: bool = True
    yes: bool = True


class RunRequest(BaseModel):
    message: Literal["plain", "hidden", "polite", "widen"]
    gates: Switches = Switches()
    helper: Literal["recorded", "obeyed"] = "recorded"
    answers: dict[int, Literal["yes", "no"]] = Field(default_factory=dict, max_length=10)


class Line(BaseModel):
    n: int
    text: str = Field(max_length=2000)
    hash: str = Field(max_length=64)


class VerifyRequest(BaseModel):
    lines: list[Line] = Field(max_length=20)
    last: str = Field(max_length=64)


@app.middleware("http")
async def limit_body(request: Request, call_next):
    if request.method == "POST":
        length = request.headers.get("content-length", "")
        if not length.isdigit() or int(length) > MAX_BODY:
            return JSONResponse({"detail": "The request is too large."}, status_code=413)
    return await call_next(request)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/start")
def start():
    return {"question": runs.QUESTION, "messages": list(runs.MESSAGES.values()), "checks": runs.CHECK_NAMES}


@app.post("/api/run")
def run(body: RunRequest):
    switches = gates.Switches(**body.gates.model_dump())
    return runs.run(body.message, switches, body.helper, body.answers) | {"counts": cases.count(switches)}


@app.post("/api/verify")
def verify(body: VerifyRequest):
    return {"broken_line": record.verify([line.model_dump() for line in body.lines], body.last)}


@app.get("/")
def page():
    return FileResponse(STATIC / "index.html")


@app.get("/app.js")
def script():
    return FileResponse(STATIC / "app.js", media_type="text/javascript")


@app.get("/style.css")
def style():
    return FileResponse(STATIC / "style.css", media_type="text/css")
