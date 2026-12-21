from __future__ import annotations

import os
import time
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .acceptance import CHECKS
from .chat import ChatRoom, Rejected
from .ticket import TICKET

STATIC = Path(os.environ.get("STATIC_DIR", Path(__file__).resolve().parents[2] / "web" / "dist"))
app = FastAPI(title="stream-viewer-feature-lab", docs_url=None, redoc_url=None)
app.state.room = ChatRoom(time.monotonic)


class SendIn(BaseModel):
    sid: str = Field(min_length=4, max_length=64)
    text: str = Field(max_length=2000)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/chat")
def chat(request: Request, after: Annotated[int, Query(ge=0)] = 0) -> dict:
    room: ChatRoom = request.app.state.room
    msgs = room.since(after)
    return {"messages": msgs, "viewers": room.viewers(), "last_id": msgs[-1]["id"] if msgs else after}


@app.post("/api/chat")
def send(request: Request, body: SendIn):
    try:
        return request.app.state.room.send(body.sid, body.text)
    except Rejected as e:
        headers = {"Retry-After": str(e.retry_after)} if e.retry_after else None
        return JSONResponse(e.body(), status_code=e.status, headers=headers)


@app.get("/api/ticket")
def ticket() -> dict:
    return TICKET


@app.post("/api/acceptance/{check_id}")
def acceptance(check_id: str) -> dict:
    check = CHECKS.get(check_id)
    if check is None:
        raise HTTPException(404, "no server-side check with that id")
    ok, detail = check()
    return {"id": check_id, "pass": ok, "detail": detail}


if STATIC.is_dir():
    app.mount("/", StaticFiles(directory=STATIC, html=True), name="web")
