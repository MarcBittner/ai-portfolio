"""FastAPI service: People agents, webhook, MCP endpoint, eval and the one-page UI."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from . import __version__, agents, data, evalm, mcp, store

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="people-ops-agent-hub", version=__version__)


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


@app.get("/health")
def health() -> dict:
    from . import llm
    return {"status": "ok", "version": __version__, "gateway": llm.configured()}


@app.get("/api/state")
def state() -> dict:
    return {"today": data.TODAY, "role": data.ROLE, "threshold": agents.THRESHOLD, "versions": agents.VERSIONS,
            "candidates": [{"id": c["id"], "name": c["name"], "skills": c["skills"], "years": c["years"], "decision": c["decision"]} for c in data.CANDIDATES],
            "employees": [{"id": e["id"], "name": e["name"], "team": e["team"]} for e in store.employees],
            "tools": list(mcp.TOOLS), "roles": list(mcp.ROLES)}


class ScreenReq(BaseModel):
    candidate: str
    version: str = "screen-v2"
    use_model: bool = False


@app.post("/api/screen")
def screen(req: ScreenReq, request: Request) -> dict:
    if req.candidate not in agents.CAND or req.version not in agents.VERSIONS:
        raise HTTPException(404, "unknown candidate or version")
    if req.use_model:
        return agents.screen_with_model(req.candidate, _visitor(request))
    return agents.screen(req.candidate, req.version)


class TimeOffReq(BaseModel):
    employee: str
    start: str
    end: str


@app.post("/api/time-off")
def time_off(req: TimeOffReq) -> dict:
    try:
        return agents.time_off(req.employee, req.start, req.end)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


class OnboardReq(BaseModel):
    employee: str


@app.post("/api/onboarding")
def onboarding(req: OnboardReq) -> dict:
    try:
        return agents.onboarding_reminders(req.employee)
    except ValueError as exc:
        raise HTTPException(404, str(exc)) from exc


@app.get("/api/records")
def records() -> list[dict]:
    return agents.record_issues()


class Hook(BaseModel):
    event_id: str
    candidate: str


@app.post("/webhooks/offer-accepted")
def offer_accepted(h: Hook) -> dict:
    try:
        return agents.offer_accepted(h.event_id, h.candidate)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.post("/mcp")
async def mcp_endpoint(request: Request) -> JSONResponse:
    role = request.headers.get("x-role", "leadership")
    try:
        msg = await request.json()
    except ValueError:
        return JSONResponse({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}}, status_code=400)
    out = mcp.handle(msg, role)
    return JSONResponse(out if out is not None else {}, status_code=200 if out is not None else 202)


@app.get("/api/eval")
def eval_get(current: str = "screen-v1", candidate: str = "screen-v2") -> dict:
    if current not in agents.VERSIONS or candidate not in agents.VERSIONS:
        raise HTTPException(404, "unknown version")
    return evalm.compare(current, candidate)


@app.get("/api/outbox")
def outbox() -> dict:
    return {"outbox": store.outbox[-40:], "audit": store.audit[-40:]}


@app.post("/api/reset")
def reset() -> dict:
    store.reset()
    return {"ok": True}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
