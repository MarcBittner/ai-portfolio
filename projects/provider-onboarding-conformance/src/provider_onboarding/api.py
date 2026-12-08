from __future__ import annotations

import json
import os
from collections import OrderedDict

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import narrate
from .sim import QUIRKS, SpecError
from .workbench import (
    CANDIDATE_SPEC,
    CHAT_MODEL,
    FRONTIER,
    REAL_MODEL,
    Workbench,
    make,
    public_entry,
)

app = FastAPI(title="provider-onboarding-conformance", version="0.1.0")
_STATIC = os.path.join(os.path.dirname(__file__), "static")
_sessions: OrderedDict[str, Workbench] = OrderedDict()
MAX_SESSIONS = 200


def wb(sid: str) -> Workbench:
    sid = (sid or "anon")[:64]
    if sid not in _sessions:
        _sessions[sid] = make()
        while len(_sessions) > MAX_SESSIONS:
            _sessions.popitem(last=False)
    _sessions.move_to_end(sid)
    return _sessions[sid]


def visitor(request: Request, sid: str) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return (fwd.split(",")[0].strip() or (request.client.host if request.client else "") or sid)


class SpecIn(BaseModel):
    spec: str = Field(max_length=6000)


class RequestIn(BaseModel):
    model: str
    prompt: str = Field(max_length=2000)
    tools: bool = False
    zdr: bool = False
    sort: str = "balanced"
    api_key: str = "pk-public"


class FaultIn(BaseModel):
    mode: str


SAMPLES = [
    {"label": "1. Summarise a ticket", "model": CHAT_MODEL, "sort": "balanced",
     "prompt": "Customer says streaming replies stop after the first chunk since Tuesday."},
    {"label": "2. Needs a tool call", "model": CHAT_MODEL, "sort": "balanced", "tools": True,
     "prompt": "What is the weather in Oslo right now?"},
    {"label": "3. Cheapest wins", "model": CHAT_MODEL, "sort": "price",
     "prompt": "Classify this message as billing, bug or feature: 'Please add SSO.'"},
    {"label": "4. Zero-data-retention only", "model": CHAT_MODEL, "sort": "quality", "zdr": True,
     "prompt": "Draft a two-line status update about the incident for the customer."},
    {"label": "5. Real model via shared gateway (about 30 s)", "model": REAL_MODEL, "sort": "price",
     "prompt": "In one sentence, why do routers fall back to a second provider?"},
    {"label": "Policy: secret in prompt", "model": CHAT_MODEL, "sort": "balanced",
     "prompt": "Debug this call, my key is sk-live-abcdef0123456789abcd and it returns 401."},
    {"label": "Policy: embargoed model, public key", "model": FRONTIER, "sort": "quality",
     "prompt": "Hello from the public API."},
    {"label": "Embargoed model, partner preview key", "model": FRONTIER, "sort": "quality",
     "api_key": "pk-partner-preview", "prompt": "Hello from a launch partner."},
]


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "gateway": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.get("/api/state")
def state(x_session: str = Header("")) -> dict:
    w = wb(x_session)
    return {"tick": w.tick_n, "fleet": w.snapshot(), "events": w.events[-20:],
            "candidate_spec": json.dumps(CANDIDATE_SPEC, indent=2), "quirks": QUIRKS,
            "samples": SAMPLES, "gateway": bool(w.gateway_url),
            "faults": {n: e.target.provider.fault for n, e in w.eps.items() if not e.real}}


def _guard(fn):
    try:
        return fn()
    except SpecError as e:
        raise HTTPException(422, str(e)) from e
    except LookupError as e:
        raise HTTPException(404, str(e)) from e
    except PermissionError as e:
        raise HTTPException(409, f"launch checklist not green: {e}") from e
    except ValueError as e:
        raise HTTPException(422, str(e)) from e


@app.post("/api/onboard")
def onboard(body: SpecIn, x_session: str = Header("")) -> dict:
    return _guard(lambda: wb(x_session).onboard(body.spec))


@app.post("/api/onboard/go-live")
def go_live(x_session: str = Header("")) -> dict:
    return _guard(lambda: wb(x_session).go_live())


@app.post("/api/onboard/gateway")
def gateway_report(request: Request, x_session: str = Header("")) -> dict:
    return _guard(lambda: wb(x_session).live_gateway_report(visitor(request, x_session)))


class BriefIn(BaseModel):
    report: dict


@app.post("/api/onboard/brief")
def brief(body: BriefIn, request: Request, x_session: str = Header("")) -> dict:
    w = wb(x_session)
    r = body.report
    if not isinstance(r.get("checks"), list) or "spec" not in r:
        raise HTTPException(422, "not a conformance report")
    return narrate.brief(r, w.gateway_url, visitor(request, x_session))


@app.post("/api/fleet/{name}/fault")
def fault(name: str, body: FaultIn, x_session: str = Header("")) -> dict:
    return _guard(lambda: wb(x_session).fault(name, body.mode))


@app.post("/api/tick")
def tick(x_session: str = Header("")) -> dict:
    w = wb(x_session)
    events = w.tick()
    return {"tick": w.tick_n, "fleet": w.snapshot(), "new_events": events}


@app.post("/api/request")
def route_request(body: RequestIn, request: Request, x_session: str = Header("")) -> dict:
    return _guard(lambda: wb(x_session).request(body.model_dump(), visitor(request, x_session)))


@app.get("/api/log")
def log(x_session: str = Header("")) -> list[dict]:
    return [public_entry(e) for e in reversed(wb(x_session).log[-50:])]


@app.post("/api/replay/{decision_id}")
def replay(decision_id: int, x_session: str = Header("")) -> dict:
    return _guard(lambda: wb(x_session).replay(decision_id))


@app.get("/api/analytics")
def analytics(x_session: str = Header("")) -> dict:
    return wb(x_session).analytics()


@app.post("/api/reset")
def reset(x_session: str = Header("")) -> dict:
    _sessions.pop((x_session or "anon")[:64], None)
    return {"ok": True}


@app.exception_handler(Exception)
def unhandled(_: Request, exc: Exception) -> JSONResponse:
    return JSONResponse({"error": {"message": f"{type(exc).__name__}: {exc}"[:200]}}, 500)


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(os.path.join(_STATIC, "index.html"))
