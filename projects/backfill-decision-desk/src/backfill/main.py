"""HTTP API and static files. Keeps nothing between requests: the browser sends the project each time."""

import os
import threading
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from backfill.plan import Inputs, PlanError, make_plan
from backfill.project import ProjectError, load_project, sample_manifest
from backfill.sandbox import SandboxError, drill, rehearse

MAX_BODY = 6_000_000
SAMPLE_INPUTS = {
    "source": "landing.wear_sessions", "column": "worn_hours", "date_column": "upload_date",
    "bad_from": "2026-10-30", "bad_to": "2026-11-11", "today": "2026-11-16", "start": "2026-11-16T20:00",
    "keep_days": 21, "credit_cap": 60, "dollars_per_credit": 3, "night_from": "01:00", "night_to": "03:30",
    "speedup": 1.7, "history_days": 138,
}

# A large project takes a lot of memory while it is planned, and the container is small.
_plans = threading.Semaphore(2)

app = FastAPI(title="Backfill decision desk")


class Ask(BaseModel):
    manifest: dict
    inputs: Inputs


class DrillAsk(Ask):
    stop_at: int = Field(ge=1, le=10_000)
    resume: bool = False


@app.middleware("http")
async def limit_body(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit():
            return JSONResponse({"detail": "The request must say how long it is."}, status_code=411)
        if int(size) > MAX_BODY:
            return JSONResponse({"detail": f"The project is larger than {MAX_BODY // 1_000_000} MB."}, status_code=413)
    return await call_next(request)


@app.exception_handler(RequestValidationError)
async def bad_request(_: Request, exc: RequestValidationError):
    first = exc.errors()[0]
    field = next((str(p) for p in reversed(first["loc"]) if isinstance(p, str) and p not in ("body", "inputs")), "")
    text = first["msg"].removeprefix("Value error, ")
    if first["type"] == "json_invalid" or (not field and first["type"] != "value_error"):
        return JSONResponse({"detail": "The request is not a project with inputs."}, status_code=422)
    return JSONResponse({"detail": text if first["type"] == "value_error" else f"{field.replace('_', ' ')}: {text}"}, status_code=422)


@app.exception_handler(PlanError)
@app.exception_handler(ProjectError)
@app.exception_handler(SandboxError)
async def refused(_: Request, exc: ValueError):
    return JSONResponse({"detail": str(exc)}, status_code=422)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/sample")
def sample():
    return {"manifest": sample_manifest(), "inputs": SAMPLE_INPUTS}


@app.post("/api/plan")
def plan(ask: Ask):
    with _plans:
        return make_plan(load_project(ask.manifest), ask.inputs)


@app.post("/api/rehearse")
def run_rehearsal(ask: Ask):
    return rehearse(load_project(ask.manifest), ask.inputs)


@app.post("/api/drill")
def run_drill(ask: DrillAsk):
    return drill(load_project(ask.manifest), ask.inputs, ask.stop_at, ask.resume)


DIST = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
if (DIST / "index.html").exists():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    @app.get("/")
    def index():
        return FileResponse(DIST / "index.html", headers={"Cache-Control": "no-cache"})
