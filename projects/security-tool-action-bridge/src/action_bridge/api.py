from __future__ import annotations

import threading
from collections import OrderedDict
from pathlib import Path
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, Header, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from .engine import Bridge, Refused

app = FastAPI(title="security-tool-action-bridge")
PAGE = Path(__file__).parent / "static" / "index.html"
MAX_VISITORS = 200
visitors: OrderedDict[str, Bridge] = OrderedDict()  # least recently used first
visitors_lock = threading.Lock()


class FreshStart(Exception):
    """The caller acts on state this process no longer has."""

    def __init__(self, bridge: Bridge) -> None:
        self.bridge = bridge


def visitor_bridge(
    request: Request, x_visitor: Annotated[str, Header(pattern=r"^[\w-]{8,64}$")] = "no-visitor-id"
) -> Bridge:
    with visitors_lock:
        known = x_visitor in visitors
        bridge = visitors[x_visitor] if known else visitors.setdefault(x_visitor, Bridge())
        visitors.move_to_end(x_visitor)
        while len(visitors) > MAX_VISITORS:
            visitors.popitem(last=False)
    request.state.bridge = bridge
    if not known and "call_id" in request.path_params:
        raise FreshStart(bridge)
    return bridge


Mine = Annotated[Bridge, Depends(visitor_bridge)]


class RunIn(BaseModel):
    fault: Literal["after", "before", "none"] = "none"


class PickIn(BaseModel):
    device: str = Field(max_length=80)


@app.middleware("http")
async def keep_private(request: Request, call_next) -> Response:
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["cache-control"] = "private, no-store"
    return response


@app.exception_handler(FreshStart)
async def fresh_start(request: Request, err: FreshStart) -> JSONResponse:
    detail = "The demo has restarted since your last step, so the sample data is new. Begin again with Run call."
    return JSONResponse({"detail": detail, **err.bridge.view()}, status_code=409)


@app.exception_handler(Refused)
async def refused(request: Request, err: Refused) -> JSONResponse:
    bridge = request.state.bridge
    call_id = request.path_params.get("call_id")
    call = bridge.view_call(call_id) if call_id in bridge.calls else None
    return JSONResponse({"detail": err.message, "call": call}, status_code=err.status)


def _done(bridge: Bridge, call_id: str) -> dict:
    return {"call": bridge.view_call(call_id)}


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/")
def page() -> FileResponse:
    return FileResponse(PAGE)


@app.get("/api/state")
def state(bridge: Mine) -> dict:
    return bridge.view()


@app.post("/api/reset")
def reset(bridge: Mine) -> dict:
    bridge.reset()
    return bridge.view()


@app.post("/api/calls/{call_id}/run")
def run(call_id: str, bridge: Mine, body: RunIn) -> dict:
    bridge.run(call_id, body.fault)
    return _done(bridge, call_id)


@app.post("/api/calls/{call_id}/pick")
def pick(call_id: str, bridge: Mine, body: PickIn) -> dict:
    bridge.pick(call_id, body.device)
    return _done(bridge, call_id)


@app.post("/api/calls/{call_id}/agent-pick")
def agent_pick(call_id: str, bridge: Mine) -> dict:
    bridge.agent_pick(call_id)
    return _done(bridge, call_id)


@app.post("/api/calls/{call_id}/approve")
def approve(call_id: str, bridge: Mine) -> dict:
    bridge.approve(call_id)
    return _done(bridge, call_id)


@app.post("/api/calls/{call_id}/read-back")
def read_back(call_id: str, bridge: Mine) -> dict:
    bridge.read_back(call_id)
    return _done(bridge, call_id)


@app.post("/api/calls/{call_id}/release")
def release(call_id: str, bridge: Mine) -> dict:
    bridge.release(call_id)
    return _done(bridge, call_id)
