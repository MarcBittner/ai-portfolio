from __future__ import annotations

import json
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse

from renderreach import __version__, sample
from renderreach.review import PlanError, review

app = FastAPI(title="render-worker-reach", version=__version__)
STATIC = Path(__file__).parent / "static"
MAX_BODY = 300_000


def _error(status: int, detail: str) -> JSONResponse:
    return JSONResponse({"detail": detail}, status_code=status)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/sample")
def get_sample(unknown_policy: bool = False) -> dict:
    return sample.plan(unknown_policy)


@app.post("/api/review")
async def post_review(request: Request):
    body = b""
    async for chunk in request.stream():
        body += chunk
        if len(body) > MAX_BODY:
            return _error(413, "plan: larger than the 300 KB this demo reads")
    try:
        data = json.loads(body)
    except (ValueError, RecursionError):
        return _error(422, "plan: the request is not valid JSON")
    if not isinstance(data, dict) or not isinstance(data.get("plan"), dict):
        return _error(422, "plan: expected an object with resource_changes")
    fixes = data.get("fixes", [])
    if not isinstance(fixes, list) or not all(isinstance(f, str) for f in fixes):
        return _error(422, "fixes: expected a list of fix names")
    try:
        return review(data["plan"], fixes)
    except PlanError as exc:
        return _error(422, str(exc))
    except (TypeError, AttributeError, RecursionError):
        return _error(422, "plan: a resource has a value of the wrong type")
