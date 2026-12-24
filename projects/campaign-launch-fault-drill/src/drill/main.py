"""Stateless by design: the browser holds the workflow text and sends it with each request."""
import os
import time
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import fix, words
from .play import Failure, play
from .spec import InputError, parse

app = FastAPI(title="Campaign launch fault drill")
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
SAMPLE = Path(__file__).parent / "sample"
MAX_BODY = 100_000
WORST = ("mismatch", "twice", "seen", "over", "left", "bare")


class Check(BaseModel):
    text: str  # parse says how long it can be, in the reader's words
    faults: int = Field(default=2, ge=1, le=3)


class Target(BaseModel):
    rule: str = Field(max_length=20)
    step: str = Field(max_length=80)


class Solve(Check):
    failure: Target | None = None


@app.middleware("http")
async def limits(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit() or int(size) > MAX_BODY:
            return JSONResponse({"detail": "That is more than this demo takes: 100 KB."}, 413)
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["cache-control"] = "private, no-store"
    return response


@app.exception_handler(RequestValidationError)
async def invalid(_: Request, e: RequestValidationError):
    first = e.errors()[0]
    where = " ".join(str(p) for p in first["loc"][1:])
    return JSONResponse({"detail": f"Cannot use this input: {where}: {first['msg']}."}, 422)


@app.exception_handler(InputError)
async def unusable(_: Request, e: InputError):
    return JSONResponse({"detail": f"{e}.".encode("utf-8", "replace").decode()}, 422)


@app.exception_handler(404)
async def lost(request: Request, _: Exception):
    """A mistyped address in the browser leads to the page, not to a line of JSON."""
    if "text/html" in request.headers.get("accept", "") and request.url.path != "/":
        return RedirectResponse("/")
    return JSONResponse({"detail": "There is nothing at this address."}, 404)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/sample")
def sample() -> dict:
    return {"sets": [{"id": n, "name": parse(t).workflow, "text": t} for n in ("launch", "receipt") for t in [(SAMPLE / f"{n}.yaml").read_text()]]}


@app.post("/api/check")
def check(body: Check) -> dict:
    spec = parse(body.text)
    got = play(spec, body.faults)
    found = sorted(got.found, key=lambda f: (f.faults, WORST.index(f.failure.rule), spec.index(f.failure.step)))
    return {
        "workflow": spec.workflow, "one": spec.one, "faults": body.faults, "states": got.states, "lanes": words.lanes(spec),
        "failures": [{
            "rule": f.failure.rule, "step": f.failure.step, "faults": f.faults, "title": words.headline(spec, f.failure, f.path[-1][2]),
            "events": words.events(spec, f), "rest": words.rest(spec, f.failure, f.path[-1][2])} for f in found]}


@app.post("/api/solve")
def solve(body: Solve) -> dict:
    target = Failure(body.failure.rule, body.failure.step) if body.failure else None
    deadline = time.thread_time() + fix.MAX_SECONDS
    changes, after = fix.solve(body.text, body.faults, target, deadline)
    before, out = parse(body.text), []
    for c in changes:
        spec, f = fix.without(before, changes, c, body.faults, target, deadline)
        out.append({"owner": c.owner, "ours": c.ours, "ask": c.ask, "why": words.headline(spec, f.failure, f.path[-1][2]),
                    "drill": words.drill(spec, f), "proof": words.proof(spec, f.failure)})
    return {"changes": out, "text": fix.changed(body.text, changes), "left": len(after.found), "states": after.states}


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
