import hashlib
import json
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import core

STATIC = Path(__file__).parent / "static"
MAX_LOG, MAX_BODY = 400, 100_000
app = FastAPI(title="Block install sequencer", docs_url=None, redoc_url=None)


@app.middleware("http")
async def small_bodies(request: Request, call_next):
    length = request.headers.get("content-length", "0")
    if request.method == "POST" and (not length.isdigit() or int(length) > MAX_BODY or "transfer-encoding" in request.headers):
        return JSONResponse({"ok": False, "field": "body", "reason": f"body: at most {MAX_BODY} bytes"}, status_code=413)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(RequestValidationError)
async def bad_request(request: Request, exc: RequestValidationError):
    first = exc.errors()[0]
    field = ".".join(str(p) for p in first["loc"][1:]) or "body"
    return JSONResponse({"ok": False, "field": field, "reason": f"{field}: {first['msg']}"}, status_code=422)


class Apply(BaseModel):
    log: list[dict[str, Any]] = Field(default_factory=list, max_length=MAX_LOG)
    message: Any = None


def digest(state):
    return hashlib.sha256(json.dumps(state, sort_keys=True).encode()).hexdigest()[:12]


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def page():
    return FileResponse(STATIC / "index.html")


@app.post("/api/apply")
def apply(body: Apply):
    state = core.replay(body.log)
    log, result = body.log, {"ok": True, "note": "state rebuilt from the log"}
    if body.message is not None:
        before = len(state["seen"])
        try:
            if len(log) >= MAX_LOG:
                raise core.Refused(f"this practice log is full ({MAX_LOG} messages): press Reset", "log")
            result = {"ok": True, "note": core.apply(state, body.message)}
            if len(state["seen"]) > before:
                log = [*log, body.message]
        except core.Refused as e:
            result = {"ok": False, "field": e.field, "reason": e.reason}
    return {"result": result, "log": log, "state": core.view(state), "digest": digest(state)}
