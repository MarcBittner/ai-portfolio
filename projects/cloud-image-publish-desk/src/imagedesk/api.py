import threading
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from pydantic import BaseModel

from . import slo
from .desk import Desk, Refused

app = FastAPI(title="cloud-image-publish-desk")
lock = threading.Lock()
desk = Desk()
PAGE = Path(__file__).with_name("static") / "index.html"


class Promote(BaseModel):
    hold_failed: bool = False


class Break(BaseModel):
    mirror: str
    fault: str = "stale"


class Step(BaseModel):
    step: str


@app.exception_handler(Refused)
def refused(_: Request, exc: Refused) -> JSONResponse:
    return JSONResponse({"error": str(exc)}, status_code=409)


def act(fn) -> dict:
    with lock:
        fn()
        return desk.snapshot()


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(PAGE)


@app.get("/api/state")
def state() -> dict:
    with lock:
        return desk.snapshot()


@app.post("/api/test")
def test() -> dict:
    return act(lambda: desk.run_tests())


@app.post("/api/promote")
def promote(body: Promote) -> dict:
    return act(lambda: desk.promote(body.hold_failed))


@app.post("/api/fix")
def fix() -> dict:
    return act(lambda: desk.fix_image())


@app.post("/api/break")
def break_mirror(body: Break) -> dict:
    return act(lambda: desk.break_mirror(body.mirror, body.fault))


@app.post("/api/runbook")
def runbook(body: Step) -> dict:
    return act(lambda: desk.runbook(body.step))


@app.post("/api/reset")
def reset() -> dict:
    global desk
    with lock:
        desk = Desk()
        return desk.snapshot()


@app.get("/api/postmortem", response_class=PlainTextResponse)
def postmortem() -> str:
    with lock:
        return desk.postmortem()


@app.get("/metrics", response_class=PlainTextResponse)
def metrics() -> str:
    with lock:
        return desk.metrics()


@app.get("/alert-rules.yaml", response_class=PlainTextResponse)
def rules() -> str:
    return slo.prometheus_rules()
