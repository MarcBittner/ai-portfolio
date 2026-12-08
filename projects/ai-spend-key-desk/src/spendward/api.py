from __future__ import annotations

import threading
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import brief, data, evaluate
from .desk import Desk
from .llm import gateway_url

app = FastAPI(title="AI spend and key desk")
_desks: OrderedDict[str, Desk] = OrderedDict()
_lock = threading.Lock()


def desk(request: Request) -> Desk:
    sid = request.headers.get("x-session", "shared")[:40]
    with _lock:
        d = _desks.pop(sid, None) or Desk()
        _desks[sid] = d
        while len(_desks) > 200:
            _desks.popitem(last=False)
    return d


def visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[-1].strip() or (request.client.host if request.client else "")


def person(name: str) -> str:
    if name not in data.PEOPLE:
        raise HTTPException(404, "unknown person")
    return name


class AccessRequest(BaseModel):
    person: str
    text: str = Field(min_length=3, max_length=600)


class Approval(BaseModel):
    approver: str


class Call(BaseModel):
    key: str = Field(max_length=80)
    model: str = Field(max_length=40)
    usd: float = Field(default=1.0, ge=0, le=1e6)


@app.get("/health")
def health():
    return {"status": "ok", "gateway": bool(gateway_url())}


@app.get("/")
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/api/overview")
def overview(request: Request):
    return desk(request).overview() | {"people": data.PEOPLE, "models": list(data.MODELS)}


@app.post("/api/requests")
def create(body: AccessRequest, request: Request):
    return desk(request).request(person(body.person), body.text, visitor(request))


@app.post("/api/requests/{rid}/approve")
def approve(rid: int, body: Approval, request: Request):
    try:
        return desk(request).approve(rid, body.approver)
    except PermissionError as e:
        raise HTTPException(403, str(e)) from e
    except ValueError as e:
        raise HTTPException(409, str(e)) from e


@app.post("/api/gateway")
def gateway(body: Call, request: Request):
    return desk(request).call(body.key, body.model, body.usd)


@app.get("/api/offboard/{name}")
def offboard_plan(name: str, request: Request):
    return desk(request).offboard_plan(person(name))


@app.post("/api/offboard/{name}")
def offboard_run(name: str, body: Approval, request: Request):
    try:
        return desk(request).offboard_run(person(name), body.approver)
    except PermissionError as e:
        raise HTTPException(403, str(e)) from e


@app.post("/api/negotiate")
def negotiate(request: Request):
    return brief.negotiation(desk(request).overview()["commit"], visitor(request))


@app.post("/api/reset")
def reset(request: Request):
    desk(request).reset()
    return {"ok": True}


@app.get("/api/eval")
def eval_report():
    return evaluate.run()
