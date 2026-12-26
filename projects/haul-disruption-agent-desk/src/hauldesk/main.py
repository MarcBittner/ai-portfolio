import os
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, Header, Request
from fastapi import Path as InPath
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import evals, llm
from .agent import FAULTS
from .desk import Desk, Refused
from .site import CRUSHER_RATE, SHOVELS, TRUCKS

DIST = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))
MAX_BODY = 5_000
RunId = Annotated[int, InPath(ge=1, le=2**53)]

app = FastAPI(title="Haul disruption agent desk", docs_url=None, redoc_url=None, openapi_url=None)
desk = Desk()


class NewLine(BaseModel):
    text: str = Field(max_length=200)


class Start(BaseModel):
    fault: str = "none"


class Answer(BaseModel):
    line: int
    value: Literal["fine", "out"]


class Approval(BaseModel):
    role: Literal["dispatcher", "supervisor"]


@app.middleware("http")
async def guard(request: Request, call_next):
    size = request.headers.get("content-length", "0")
    if request.method == "POST" and (not size.isdigit() or int(size) > MAX_BODY):
        return JSONResponse({"detail": "That is too long."}, 413)
    response = await call_next(request)
    hashed = request.url.path.startswith("/assets/") and response.status_code == 200
    response.headers["Cache-Control"] = "public, max-age=31536000, immutable" if hashed else "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.exception_handler(Refused)
async def refused(_: Request, problem: Refused):
    return JSONResponse({"detail": str(problem)}, problem.code)


@app.exception_handler(404)
async def unknown(request: Request, _):
    """A mistyped page address leads to the desk. Files and the API keep their 404."""
    path = request.url.path
    if request.method == "GET" and not path.startswith(("/api/", "/assets/")) and "." not in path and path != "/":
        return RedirectResponse("/")
    return JSONResponse({"detail": "Not found."}, 404)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/site")
def site():
    return {
        "faults": [{"id": key, "name": name} for key, name in FAULTS.items()], "model": llm.connected(), "crusher": CRUSHER_RATE,
        "shovels": [{"id": s.id, "material": s.material, "clay": s.clay, "rate": s.rate, "routes": s.routes} for s in SHOVELS.values()],
        "trucks": {t.id: t.payload for t in TRUCKS.values()},
    }


@app.post("/api/visits", status_code=201)
def open_visit():
    return desk.view(desk.open())


@app.get("/api/visit")
def view(x_visit: str = Header("")):
    desk.know(x_visit)
    return desk.view(x_visit)


@app.post("/api/lines")
def add_line(line: NewLine, x_visit: str = Header("")):
    desk.know(x_visit)
    desk.add_line(x_visit, line.text)
    return desk.view(x_visit)


@app.post("/api/runs")
def start(order: Start, x_visit: str = Header("")):
    desk.know(x_visit)
    desk.start(x_visit, order.fault)
    return desk.view(x_visit)


@app.post("/api/runs/{run}/resume")
def resume(run: RunId, x_visit: str = Header("")):
    desk.know(x_visit)
    desk.resume(x_visit, run)
    return desk.view(x_visit)


@app.post("/api/runs/{run}/answer")
def answer(run: RunId, given: Answer, x_visit: str = Header("")):
    desk.know(x_visit)
    desk.answer(x_visit, run, given.line, given.value)
    return desk.view(x_visit)


@app.post("/api/runs/{run}/approve")
def approve(run: RunId, given: Approval, x_visit: str = Header("")):
    desk.know(x_visit)
    desk.approve(x_visit, run, given.role)
    return desk.view(x_visit)


@app.post("/api/evals")
def run_evals(x_visit: str = Header("")):
    desk.know(x_visit)
    return evals.evaluate(x_visit)


if DIST.is_dir():
    app.mount("/", StaticFiles(directory=DIST, html=True), name="web")
