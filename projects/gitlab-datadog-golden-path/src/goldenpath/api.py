import threading
import time
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import telemetry
from .platform import Platform
from .templates import render

app = FastAPI(title="Golden path desk")
platform = Platform()
lock = threading.Lock()


class NewService(BaseModel):
    name: str = Field(pattern=r"^[a-z][a-z0-9-]{2,30}[a-z0-9]$")
    team: str = Field(pattern=r"^[a-z][a-z0-9-]{1,20}$")
    target: float = Field(ge=90, le=99.99)
    latency_ms: int = Field(ge=50, le=10000)


@app.middleware("http")
async def measure(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    telemetry.emit(response.status_code, time.perf_counter() - start)
    return response


@app.get("/")
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/health")
def health():
    return {"status": "ok"}


def _known(name):
    if name not in platform.services:
        raise HTTPException(404, "No such service.")


@app.get("/api/services")
def services():
    with lock:
        return [platform.view(name) for name in platform.services]


@app.post("/api/services")
def create(new: NewService):
    with lock:
        try:
            platform.add(new.name, new.team, new.target, new.latency_ms)
        except ValueError as error:
            raise HTTPException(409, str(error)) from error
        return platform.view(new.name)


@app.get("/api/services/{name}/files")
def files(name: str):
    with lock:
        _known(name)
        s = platform.services[name]
        return render(s["name"], s["team"], s["target"], s["latency_ms"])


@app.post("/api/services/{name}/{action}")
def act(name: str, action: str):
    actions = {"pipeline": platform.run_pipeline, "promote": platform.promote, "reconcile": platform.reconcile,
               "fail": platform.fail_release, "rollback": platform.roll_back}
    with lock:
        _known(name)
        if action not in actions:
            raise HTTPException(404, "No such action.")
        try:
            actions[action](name)
        except ValueError as error:
            raise HTTPException(409, str(error)) from error
        return platform.view(name)


@app.post("/api/reset")
def reset():
    with lock:
        platform.reset()
    return {"status": "reset"}
