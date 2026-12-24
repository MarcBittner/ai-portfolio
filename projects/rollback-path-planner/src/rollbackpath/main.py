"""HTTP side. Nothing is stored: the browser holds the files and sends them with every question."""
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import ai
from .bundle import LAYERS, SETTINGS, BadBundle, Release, read, sample_files
from .plan import advise
from .rehearse import run
from .runbook import script

MAX_BYTES = 600_000
app = FastAPI(title="Rollback path planner")


class Bundle(BaseModel):
    files: dict[str, str] = Field(max_length=40)
    settings: dict[str, str | float | bool | None] = Field(default_factory=dict, max_length=20)


class StepChoice(BaseModel):
    id: str = Field(max_length=400)
    skip: bool = False
    sql: str | None = Field(default=None, max_length=20_000)


class Plan(Bundle):
    option: str = Field(max_length=20)
    steps: list[StepChoice] = Field(max_length=60)


@app.middleware("http")
async def size_limit(request: Request, call_next):
    if request.method == "POST":
        body = b""
        async for part in request.stream():
            body += part
            if len(body) > MAX_BYTES:
                return JSONResponse({"detail": f"The files are larger than {MAX_BYTES // 1000} KB together."}, 413)
        request._body = body
    return await call_next(request)


@app.exception_handler(BadBundle)
def bad_bundle(_: Request, e: BadBundle):
    return JSONResponse({"detail": str(e)}, 422)


@app.exception_handler(RequestValidationError)
def bad_request(_: Request, e: RequestValidationError):
    where = e.errors()[0]["loc"]
    if where[-1] == "sql":
        return JSONResponse({"detail": "The SQL of a step is longer than 20,000 characters."}, 422)
    return JSONResponse({"detail": f"This part of the request cannot be read: {where[-1]}."}, 422)


@app.exception_handler(RecursionError)
def too_deep(_: Request, e: RecursionError):
    return JSONResponse({"detail": "A file is nested too deeply to be read."}, 422)


def load(b: Bundle) -> Release:
    unknown = sorted(set(b.files) - set(LAYERS))
    if unknown:
        raise HTTPException(422, f"No file named {unknown[0]} is expected here.")
    return read(b.files, {k: v for k, v in b.settings.items() if k in SETTINGS})


def rehearse(b: Plan) -> tuple[Release, dict, dict]:
    r = load(b)
    option = next((o for o in advise(r)["options"] if o["key"] == b.option and o["steps"]), None)
    if not option:
        raise HTTPException(422, "This way out does not exist for these files any more. Press Check again.")
    steps = {s["id"]: s for s in option["steps"]}
    if sorted(s.id for s in b.steps) != sorted(steps):
        raise HTTPException(422, "The list of steps does not match these files any more. Press Check again.")
    chosen = [steps[s.id] | {"skip": s.skip} | ({"sql": s.sql} if s.sql is not None and "sql" in steps[s.id] else {})
              for s in b.steps]
    return r, option, run(r, chosen)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/sample")
def sample():
    return {"files": sample_files(), "layers": LAYERS, "model": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.post("/api/advise")
def get_advice(b: Bundle):
    return advise(load(b))


@app.post("/api/rehearse")
def get_rehearsal(b: Plan):
    r, _, rehearsal = rehearse(b)
    sql = next((s["sql"] for s in rehearsal["steps"] if s["kind"] == "ddl" and not s["skip"]), None)
    return {"rehearsal": rehearsal, "checks": ai.review(r, sql) if sql is not None else []}


@app.post("/api/draft-repair")
def draft_repair(b: Bundle):
    return ai.draft(load(b))


@app.post("/api/runbook", response_class=PlainTextResponse)
def runbook(b: Plan):
    r, option, rehearsal = rehearse(b)
    if not rehearsal["safe"]:
        raise HTTPException(409, "This plan breaks something, so there is no runbook for it.")
    return script(option["title"], rehearsal, r.partly_checked)


dist = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True))
