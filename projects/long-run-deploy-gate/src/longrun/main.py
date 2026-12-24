"""Web app. It keeps nothing: every check carries its own three files."""

import json
from importlib.resources import files

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ValidationError
from starlette.concurrency import run_in_threadpool

from . import evidence, forecast
from .jobspec import MAX_CHARS, InputError

ROOT = files("longrun")
MAX_BODY = 5 * MAX_CHARS
SAMPLE = {key: (ROOT / "sample" / name).read_text() for key, name in {
    "running": "running.nomad.hcl", "merged": "merged.nomad.hcl", "cluster": "cluster.yaml"}.items()}

app = FastAPI(title="Long-run deploy gate")


class Files(BaseModel):
    running: str
    merged: str
    cluster: str
    ship_at: str | None = None


@app.exception_handler(InputError)
def bad_input(_: Request, error: InputError):
    return JSONResponse({"error": str(error)}, 422)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/sample")
def sample():
    return SAMPLE


@app.get("/api/evidence")
def recorded():
    return evidence.table()


@app.post("/api/check")
async def check(request: Request):
    body = bytearray()
    async for part in request.stream():
        body += part
        if len(body) > MAX_BODY:
            return JSONResponse({"error": "The three files together are too large."}, 413)
    try:
        sent = Files.model_validate(json.loads(body))
    except (ValueError, ValidationError, RecursionError):
        raise InputError("Send JSON with the text fields running, merged and cluster.") from None
    return await run_in_threadpool(forecast.check, sent.running, sent.merged, sent.cluster, sent.ship_at)


@app.get("/")
def page():
    return FileResponse(ROOT / "static" / "index.html", headers={"Cache-Control": "no-cache"})


app.mount("/static", StaticFiles(directory=str(ROOT / "static")), name="static")
