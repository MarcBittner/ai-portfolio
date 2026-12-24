import asyncio
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import model
from .checks import check_reply
from .gate import GROUPS, run_gate
from .sample import VERSIONS, build
from .suite import SuiteError, dump, parse, read_case

WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
SAMPLE = dump(build())
app = FastAPI(title="Coach reply release gate")
MAX_REQUEST = 6_000_000  # a full suite with every quote escaped, and the rewrites
slots = asyncio.Semaphore(4)


@app.middleware("http")
async def limits(request: Request, call_next):
    size = request.headers.get("content-length", "")
    if request.method == "POST" and not (size.isdecimal() and int(size) <= MAX_REQUEST):
        return JSONResponse({"detail": "The request is too large"}, 413)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    if not request.url.path.startswith("/assets/"):
        response.headers["Cache-Control"] = "no-store" if request.url.path.startswith("/api/") else "no-cache"
    return response


@app.exception_handler(RequestValidationError)
async def unreadable(_: Request, __: RequestValidationError) -> JSONResponse:
    return JSONResponse({"detail": "The server could not read this input"}, 422)


class Gate(BaseModel):
    suite: str | None = None
    live: str = Field(default=VERSIONS[0], max_length=40)
    new: str = Field(default=VERSIONS[1], max_length=40)
    min_cases: int = Field(default=4, ge=1, le=1000)
    required: list[str] = list(GROUPS)
    edits: dict[str, str] = {}


class Check(BaseModel):
    case: dict
    reply: str = Field(max_length=2000)


class Ask(BaseModel):
    case: dict
    instructions: str = Field(default=model.DEFAULT, max_length=1500)


def one_case(raw: dict) -> dict:
    try:
        return read_case(raw)
    except SuiteError as e:
        raise HTTPException(422, str(e)) from None


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/sample")
def sample() -> dict:
    return {"suite": SAMPLE, "instructions": model.DEFAULT, "groups": GROUPS, "model": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.post("/api/gate")
def gate(g: Gate) -> dict:
    try:
        s = parse(SAMPLE if g.suite is None else g.suite)
    except SuiteError as e:
        raise HTTPException(422, str(e)) from None
    for name in (g.live, g.new):
        if name not in s.versions:
            raise HTTPException(422, f"The suite has no replies of version {name}. It has: {', '.join(s.versions[:10]) or 'none'}")
    if g.live == g.new:
        raise HTTPException(422, "Choose two different versions")
    for cid, reply in g.edits.items():
        if cid not in s.cases:
            raise HTTPException(422, f"There is no case {cid[:40]}")
        if len(reply) > 2000:
            raise HTTPException(422, "A reply may have at most 2000 characters")
        # An edited reply is a new text: the recorded judge score and clinician label no longer belong to it.
        s.replies[(cid, g.new)] = {"text": reply, "judge": None, "clinician": None}
    out = run_gate(s, g.live, g.new, g.min_cases, tuple(x for x in g.required if x in GROUPS))
    for c in out["cases"]:
        c["trace"], c["meals"] = s.cases[c["id"]]["trace"], s.cases[c["id"]]["meals"]
    return {**out, "versions": s.versions}


@app.post("/api/check")
def check(body: Check) -> dict:
    return check_reply(one_case(body.case), body.reply)


@app.post("/api/ask")
async def ask(body: Ask, request: Request) -> dict:
    case = one_case(body.case)
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip()[:60]
    async with slots:
        return await model.ask(case, body.instructions, visitor)


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
