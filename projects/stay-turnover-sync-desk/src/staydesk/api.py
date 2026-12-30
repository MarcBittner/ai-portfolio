import os
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import engine, sample

app = FastAPI(title="Stay turnover and sync desk", docs_url=None, redoc_url=None, openapi_url=None)


class Event(BaseModel):
    event_id: str = Field(max_length=24)
    channel: str = Field(max_length=24)
    ref: str = Field(max_length=24)
    version: int = Field(ge=1, le=99)
    kind: Literal["booked", "changed", "cancelled"]
    home: str = Field(default="", max_length=24)
    arrive: int = 0
    depart: int = 0
    guests: int = 1
    arrive_time: str = Field(default="16:00", max_length=5)
    depart_time: str = Field(default="11:00", max_length=5)


class State(BaseModel):
    added: list[Event] = Field(default_factory=list, max_length=20)
    approved: list[str] = Field(default_factory=list, max_length=40)


@app.middleware("http")
async def limits(request, call_next):
    length = request.headers.get("content-length", "0")
    if not length.isdigit() or int(length) > 20_000:
        return JSONResponse({"detail": "request: too large"}, 413)
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["cache-control"] = "private, no-store"
    return response


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/site")
def site():
    return {"homes": sample.HOMES, "channels": sample.CHANNELS}


@app.post("/api/desk")
def desk(state: State):
    try:
        added = [engine.check(e.model_dump()) for e in state.added]
        return engine.run(sample.EVENTS + added, state.approved)
    except engine.BadEvent as exc:
        raise HTTPException(422, str(exc)) from None


dist = Path(os.environ.get("WEB_DIST", "web/dist"))
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True), name="web")
