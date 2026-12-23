import subprocess
import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from upgradedesk import engine

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Helm chart upgrade desk")
_renders = threading.BoundedSemaphore(3)


class Check(BaseModel):
    app: str
    env: str
    gke: str = "1.30"
    values: str = Field(max_length=engine.MAX_VALUES_BYTES)
    planned: list[str] = []


class Fix(BaseModel):
    app: str
    values: str = Field(max_length=engine.MAX_VALUES_BYTES)


class Sync(BaseModel):
    app: str
    env: str
    gke: str = "1.30"
    values: dict[str, str]
    planned: dict[str, list[str]] = {}
    synced: list[str] = []


@app.exception_handler(engine.InputError)
def input_error(_: Request, exc: engine.InputError):
    return JSONResponse({"detail": str(exc)}, status_code=422)


@app.exception_handler(subprocess.TimeoutExpired)
def too_slow(_: Request, __: subprocess.TimeoutExpired):
    return JSONResponse({"detail": "helm took too long to render"}, status_code=424)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/apps")
def apps():
    return {
        "envs": engine.ENVS,
        "gke": engine.GKE_VERSIONS,
        "apps": [
            {"id": key, **meta, "values": {e: engine.default_values(key, e) for e in engine.ENVS}}
            for key, meta in engine.APPS.items()
        ],
    }


@app.post("/api/preflight")
def preflight(body: Check):
    with _renders:
        return engine.preflight(body.app, body.env, body.values, body.gke, tuple(body.planned))


@app.post("/api/fix")
def fix(body: Fix):
    if body.app not in engine.APPS:
        raise engine.InputError("unknown application")
    return {"values": engine.move_ignored_values(body.app, body.values)}


@app.post("/api/sync")
def sync(body: Sync):
    if body.env not in engine.ENVS:
        raise engine.InputError("unknown environment")
    chain = engine.ENVS[: engine.ENVS.index(body.env) + 1]
    for env in chain[:-1]:
        if env not in body.synced:
            raise HTTPException(409, f"Sync {env} first: {body.env} is promoted only after it.")
    with _renders:
        for env in chain:
            if len(body.values.get(env, "")) > engine.MAX_VALUES_BYTES or env not in body.values:
                raise engine.InputError(f"missing or oversized values for {env}")
            report = engine.preflight(body.app, env, body.values[env], body.gke, tuple(body.planned.get(env, [])))
            if report["blockers"]:
                raise HTTPException(409, f"{env} has {report['blockers']} blocker(s). Fix them before {body.env}.")
    return {
        "synced": sorted({*body.synced, body.env}, key=engine.ENVS.index),
        "application": engine.application_manifest(body.app, body.env, engine.parse_values(body.values[body.env])),
        "runbook": engine.runbook(report),
    }


app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
