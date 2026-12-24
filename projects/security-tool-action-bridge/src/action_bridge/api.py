from __future__ import annotations

from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from .engine import Bridge, Refused

app = FastAPI(title="security-tool-action-bridge")
bridge = Bridge()
PAGE = Path(__file__).parent / "static" / "index.html"


class RunIn(BaseModel):
    fault: Literal["after", "before", "none"] = "none"


class PickIn(BaseModel):
    device: str = Field(max_length=80)


@app.exception_handler(Refused)
async def refused(request: Request, err: Refused) -> JSONResponse:
    call_id = request.path_params.get("call_id")
    call = bridge.view_call(call_id) if call_id in bridge.calls else None
    return JSONResponse({"detail": err.message, "call": call}, status_code=err.status)


def _done(call_id: str) -> dict:
    return {"call": bridge.view_call(call_id)}


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/")
def page() -> FileResponse:
    return FileResponse(PAGE)


@app.get("/api/state")
def state() -> dict:
    return bridge.view()


@app.post("/api/reset")
def reset() -> dict:
    bridge.reset()
    return bridge.view()


@app.post("/api/calls/{call_id}/run")
def run(call_id: str, body: RunIn) -> dict:
    bridge.run(call_id, body.fault)
    return _done(call_id)


@app.post("/api/calls/{call_id}/pick")
def pick(call_id: str, body: PickIn) -> dict:
    bridge.pick(call_id, body.device)
    return _done(call_id)


@app.post("/api/calls/{call_id}/agent-pick")
def agent_pick(call_id: str) -> dict:
    bridge.agent_pick(call_id)
    return _done(call_id)


@app.post("/api/calls/{call_id}/approve")
def approve(call_id: str) -> dict:
    bridge.approve(call_id)
    return _done(call_id)


@app.post("/api/calls/{call_id}/read-back")
def read_back(call_id: str) -> dict:
    bridge.read_back(call_id)
    return _done(call_id)


@app.post("/api/calls/{call_id}/release")
def release(call_id: str) -> dict:
    bridge.release(call_id)
    return _done(call_id)
