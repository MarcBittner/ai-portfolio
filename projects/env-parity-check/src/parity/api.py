from __future__ import annotations

import json
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse

from parity import __version__
from parity.check import check
from parity.inputs import InputError
from parity.sample import sample

app = FastAPI(title="env-parity-check", version=__version__)
STATIC = Path(__file__).parent / "static"
MAX_BODY = 100_000


def _error(status: int, detail: str) -> JSONResponse:
    return JSONResponse({"detail": detail}, status_code=status, headers={"Cache-Control": "no-store"})


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/sample")
def get_sample() -> dict:
    return sample()


@app.post("/api/check")
async def post_check(request: Request):
    body = b""
    async for chunk in request.stream():
        body += chunk
        if len(body) > MAX_BODY:
            return _error(413, "inputs: larger than the 100 KB this demo reads")
    try:
        data = json.loads(body)
    except (ValueError, RecursionError):
        return _error(422, "inputs: the request is not valid JSON")
    if not isinstance(data, dict):
        return _error(422, "inputs: expected dev, prestaging and prod")
    try:
        return JSONResponse(check(data, data.get("platform", "ecs"), data.get("migration", "none")), headers={"Cache-Control": "no-store"})
    except InputError as exc:
        return _error(422, str(exc))
