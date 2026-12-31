from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import engine

HERE = Path(__file__).parent
app = FastAPI(title="Release Wait Desk", docs_url=None, redoc_url=None)


class Ask(BaseModel):
    pipeline: str = Field(max_length=engine.MAX_TEXT)
    apply: list[str] = Field(default_factory=list, max_length=20)
    cache_percent: int = Field(35, ge=10, le=100)
    minutes: dict[str, float] = Field(default_factory=dict, max_length=engine.MAX_JOBS)


@app.exception_handler(RequestValidationError)
async def invalid(_: Request, exc: RequestValidationError):
    e = exc.errors()[0]
    return JSONResponse({"error": f"{'.'.join(str(x) for x in e['loc'][1:])}: {e['msg']}"}, status_code=422)


@app.exception_handler(engine.Unreadable)
async def unreadable(_: Request, exc: engine.Unreadable):
    return JSONResponse({"error": str(exc)}, status_code=422)


@app.middleware("http")
async def limits(request: Request, call_next):
    if request.method == "POST" and int(request.headers.get("content-length") or 0) > 200_000:
        return JSONResponse({"error": "request: too large."}, status_code=413)
    response = await call_next(request)
    response.headers["Content-Security-Policy"] = "default-src 'self'; style-src 'self'; script-src 'self'; img-src 'self' data:"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/sample")
def sample():
    return {"pipeline": (HERE / "sample.yml").read_text(), "minutes_per_step": engine.MINUTES}


@app.post("/api/plan")
def plan(ask: Ask):
    typed = {k: v for k, v in ask.minutes.items() if 0 < v <= 600}
    if len(typed) != len(ask.minutes):
        raise engine.Unreadable("minutes: each job time must be above 0 and at most 600.")
    try:
        return engine.plan(ask.pipeline, ask.apply, ask.cache_percent, typed)
    except (TypeError, AttributeError, KeyError, ZeroDivisionError, RecursionError):
        raise engine.Unreadable("pipeline: a field has a shape this app does not read.") from None


app.mount("/", StaticFiles(directory=HERE / "static", html=True), name="static")
