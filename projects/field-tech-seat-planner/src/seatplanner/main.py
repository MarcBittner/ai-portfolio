import os
from pathlib import Path
from threading import BoundedSemaphore

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles

from . import intake, plan, sample
from .model import Rules, Scenario, Strict

MAX_BODY = 4_000_000
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
# Two plans at a time keep the memory of a small machine in bounds; further visitors wait their turn.
solver = BoundedSemaphore(2)

app = FastAPI(title="Field tech seat planner")
app.add_middleware(GZipMiddleware, minimum_size=1000)


class Files(Strict):
    offices_csv: str
    team_csv: str
    tickets_csv: str


@app.middleware("http")
async def limit_body(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit():
            return JSONResponse({"detail": "Send the length of the body"}, 411)
        if int(size) > MAX_BODY:
            return JSONResponse({"detail": "This demo reads up to 4 MB at a time"}, 413)
    return await call_next(request)


@app.exception_handler(RequestValidationError)
def invalid(_: Request, e: RequestValidationError) -> JSONResponse:
    return JSONResponse({"detail": intake.problem(e)}, 422)


@app.exception_handler(ValueError)
@app.exception_handler(RuntimeError)
def refused(_: Request, e: Exception) -> JSONResponse:
    return JSONResponse({"detail": str(e)}, 422)


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@app.get("/api/sample")
def get_sample() -> dict:
    return {**sample.sample(), "rules": Rules().model_dump()}


@app.get("/api/sample/tickets.csv", response_class=PlainTextResponse)
def get_tickets() -> str:
    return sample.tickets_csv()


@app.post("/api/plan")
def post_plan(s: Scenario) -> dict:
    with solver:
        return plan.decide(s)


@app.post("/api/stress")
def post_stress(s: Scenario) -> dict:
    with solver:
        return plan.stress(s)


@app.post("/api/import")
def post_import(f: Files) -> dict:
    return intake.read(f.offices_csv, f.team_csv, f.tickets_csv)


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
