from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import core

STATIC = Path(__file__).parent / "static"
MAX_BODY = 50_000
app = FastAPI(title="Operations layer", docs_url=None, redoc_url=None)
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.middleware("http")
async def small_bodies(request: Request, call_next):
    length = request.headers.get("content-length", "0")
    if request.method == "POST" and (not length.isdigit() or int(length) > MAX_BODY or "transfer-encoding" in request.headers):
        return JSONResponse({"ok": False, "field": "body", "reason": f"body: at most {MAX_BODY} bytes"}, status_code=413)
    return await call_next(request)


@app.exception_handler(RequestValidationError)
async def bad_request(request: Request, exc: RequestValidationError):
    first = exc.errors()[0]
    field = ".".join(str(p) for p in first["loc"][1:]) or "body"
    return JSONResponse({"ok": False, "field": field, "reason": f"{field}: {first['msg']}"}, status_code=422)


class Replay(BaseModel):
    ops: list[dict[str, Any]] = Field(default_factory=list, max_length=200)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def page():
    return FileResponse(STATIC / "index.html")


@app.post("/api/replay")
def replay(body: Replay):
    return core.replay(body.ops)
