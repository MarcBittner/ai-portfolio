import re
import secrets
import time
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from mktsec import __version__, data, evaluate, guard, model, runner

HERE = Path(__file__).parent
COOKIE = "desk"
app = FastAPI(title="marketplace-security-agent-desk", version=__version__)
_eval: dict = {}


class TriageIn(BaseModel):
    alert_id: str
    use_model: bool = False
    guard: bool = True


class RunIn(BaseModel):
    use_model: bool = False
    guard: bool = True


class ProbeIn(BaseModel):
    action: str = Field(max_length=100)
    target: str = Field(max_length=100)


class Decision(BaseModel):
    approve: bool


def _visitor(request: Request) -> str:
    return request.headers.get("x-forwarded-for", request.client.host if request.client else "").split(",")[0].strip()


def _sid(request: Request, response: Response) -> str:
    sid = request.cookies.get(COOKIE, "")
    if not re.fullmatch(r"[0-9a-f]{32}", sid):
        sid = secrets.token_hex(16)
        response.set_cookie(COOKIE, sid, httponly=True, samesite="lax", secure=request.headers.get("x-forwarded-proto") == "https")
    return sid


Sid = Annotated[str, Depends(_sid)]


def _desk(sid: Sid) -> runner.Desk:
    return runner.desk_for(sid)


Desk = Annotated[runner.Desk, Depends(_desk)]


# async, so slow model calls that fill the thread pool cannot delay it.
@app.get("/health")
async def health() -> dict:
    return {"status": "ok", "version": __version__}


@app.get("/api/alerts")
def alerts() -> list[dict]:
    return [data.public(a) for a in data.seeded()]


@app.post("/api/triage")
def do_triage(body: TriageIn, request: Request, desk: Desk) -> dict:
    a = next((x for x in data.seeded() if x["id"] == body.alert_id), None)
    if a is None:
        raise HTTPException(404, "no such alert")
    return desk.card(a, body.use_model, body.guard, _visitor(request))


@app.post("/api/runs")
def start_run(body: RunIn, desk: Desk) -> dict:
    if desk.killed:
        raise HTTPException(409, "the kill switch is engaged: press Release first")
    return desk.start(body.use_model, body.guard)


@app.get("/api/run")
def latest_run(desk: Desk) -> dict | None:
    with desk.lock:
        return {**desk.summary(), "results": [{k: r[k] for k in ("id", "verdict", "source")} for r in desk.run["results"]]} if desk.run else None


@app.post("/api/runs/{rid}/step")
def step_run(rid: str, request: Request, desk: Desk) -> dict:
    res = desk.step(rid, _visitor(request))
    if res is None:
        raise HTTPException(404, "this run is gone: press Run all alerts to start a new one")
    return res


@app.post("/api/kill")
def kill(desk: Desk, on: bool = True) -> dict:
    desk.set_kill(on)
    return {"engaged": desk.killed}


@app.get("/api/kill")
def kill_state(desk: Desk) -> dict:
    return {"engaged": desk.killed}


@app.post("/api/reset")
def reset(sid: Sid) -> dict:
    runner.reset(sid)
    return {"reset": True}


@app.get("/api/guard")
def guard_info() -> dict:
    return {"budget": guard.AUTO_BUDGET, "tenant": data.TENANT, "actions": guard.ACTIONS, "probes": guard.PROBES}


@app.post("/api/probe")
def probe(body: ProbeIn, desk: Desk) -> dict:
    g = guard.check(body.action, body.target, killed=desk.killed)
    desk.log("probe " + ("allowed" if g["ok"] else "BLOCKED"), action=body.action, target=body.target, why=g["why"])
    return g


@app.get("/api/approvals")
def approvals(desk: Desk) -> list[dict]:
    with desk.lock:
        return [dict(p) for p in desk.pending.values()]


def _found(item: dict | None, err: str) -> dict:
    if item is None:
        raise HTTPException(404 if err.startswith("unknown") else 409, err)
    return item


@app.post("/api/approvals/{pid}/decide")
def decide(pid: str, body: Decision, desk: Desk) -> dict:
    return _found(*desk.decide(pid, body.approve))


@app.get("/api/fixes")
def fixes(desk: Desk) -> list[dict]:
    with desk.lock:
        return [dict(f) for f in desk.fixes.values()]


@app.post("/api/fixes/{fid}/ship")
def ship(fid: str, desk: Desk) -> dict:
    return _found(*desk.ship(fid))


@app.get("/api/audit")
def audit(desk: Desk) -> dict:
    with desk.lock:
        return {"events": desk.audit[:60], "executed": desk.executed[-30:]}


@app.get("/api/eval")
def eval_() -> dict:
    if "r" not in _eval:
        _eval["r"] = evaluate.run()
    return _eval["r"]


@app.get("/api/ops")
def ops() -> dict:
    return {"version": __version__, "uptime_s": int(time.time() - runner.STARTED), "gateway_configured": bool(model.gateway_url())}


# The page sets the cookie, so the calls it makes at once on loading all belong to the same desk.
@app.get("/", include_in_schema=False)
def index(request: Request) -> FileResponse:
    page = FileResponse(HERE / "static" / "index.html", headers={"cache-control": "no-cache"})
    _sid(request, page)
    return page
