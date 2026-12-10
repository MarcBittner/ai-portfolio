from __future__ import annotations

import re
from collections import OrderedDict
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import llm, planner, service
from .bus import make_bus
from .evaluate import load_test, run_eval

STATIC = Path(__file__).parent / "static"
SESSIONS: OrderedDict[str, service.Session] = OrderedDict()


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.bus = make_bus()
    await app.state.bus.start()
    yield
    await app.state.bus.stop()


app = FastAPI(title="Convoy plan event gate", lifespan=lifespan)


def session_for(sid: str) -> service.Session:
    if not re.fullmatch(r"[a-z0-9]{8,32}", sid):
        raise HTTPException(400, "x-session must be 8 to 32 lower-case letters or digits")
    if sid not in SESSIONS:
        SESSIONS[sid] = service.Session(sid)
        while len(SESSIONS) > 200:
            SESSIONS.popitem(last=False)
    SESSIONS.move_to_end(sid)
    return SESSIONS[sid]


def state(session: service.Session) -> dict:
    bus = app.state.bus
    return {"world": session.world.public(), "events": bus.log.events(session.id), "bus": bus.name}


class Draft(BaseModel):
    planner: Literal["sample", "rules", "model"] = "sample"


class Approval(BaseModel):
    plan_id: str = Field(max_length=40)
    approver: str = Field("", max_length=60)


@app.exception_handler(llm.LimitReached)
def limit(_: Request, __: llm.LimitReached) -> JSONResponse:
    return JSONResponse({"detail": "Free model allowance used up for this hour. The rules planner still works."}, 429)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "bus": app.state.bus.name, "model_configured": llm.enabled()}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/state")
def get_state(x_session: str = Header()) -> dict:
    return state(session_for(x_session))


@app.post("/api/reset")
def reset(x_session: str = Header()) -> dict:
    SESSIONS.pop(x_session, None)
    app.state.bus.log.by_session.pop(x_session, None)
    return state(session_for(x_session))


@app.post("/api/draft")
async def draft(body: Draft, request: Request, x_session: str = Header()) -> dict:
    session = session_for(x_session)
    attempts: list[dict] = []
    note = ""
    if body.planner == "sample":
        raw, source = planner.FLAWED_SAMPLE, "recorded sample draft (shows what the gate catches)"
    elif body.planner == "rules":
        raw, source = planner.rules_plan(session.world), "rules planner (no model)"
        if not raw["convoys"]:
            raise HTTPException(409, "Nothing can be planned from what is left: " + raw["rationale"] + " Press Reset.")
    else:
        visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
        attempts, source = await run_in_threadpool(planner.model_plan, session.world, visitor)
        if attempts:
            raw = attempts[-1]["proposal"]
        else:
            raw, source = planner.rules_plan(session.world), "rules planner: no model answered"
            note = "The model did not answer, so the rules planner drafted this one."
    record = await service.submit(session, app.state.bus, raw, source)
    return {**record, "note": note, "attempts": attempts, **state(session)}


@app.post("/api/approve")
async def approve(body: Approval, x_session: str = Header()):
    session = session_for(x_session)
    try:
        result = await service.approve(session, app.state.bus, body.plan_id, body.approver)
    except service.Refused as e:
        return JSONResponse({"detail": str(e), "gate": e.gate, **state(session)}, e.status)
    return {**result, **state(session)}


@app.post("/api/close-route/{route_id}")
def close_route(route_id: str, x_session: str = Header()) -> dict:
    session = session_for(x_session)
    if route_id not in session.world.routes:
        raise HTTPException(404, "unknown route")
    if session.world.routes[route_id].open:
        session.world.close_route(route_id)
    return state(session)


@app.get("/api/eval")
def evals() -> dict:
    return run_eval()


@app.post("/api/load-test")
def load() -> dict:
    return load_test()
