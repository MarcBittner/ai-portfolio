from __future__ import annotations

import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import __version__, evaluate, evidence, llm, world
from .core import Refused, System, clock

app = FastAPI(title="field-station-access-desk", version=__version__)
STATIC = Path(__file__).parent / "static"
lock = threading.Lock()
system = System()


class Ask(BaseModel):
    who: str
    text: str = Field(min_length=3, max_length=400)


class Approve(BaseModel):
    approver: str


class Use(BaseModel):
    grant: str
    action: str


class Who(BaseModel):
    who: str


class Link(BaseModel):
    station: str
    online: bool


class Advance(BaseModel):
    minutes: int = Field(ge=1, le=480)


class Summary(BaseModel):
    use_model: bool = False


@app.exception_handler(Refused)
def refused(_: Request, e: Refused):
    return JSONResponse({"detail": str(e)}, status_code=409)


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    return {"status": "ok", "version": __version__, "gateway_configured": bool(llm.gateway_url())}


@app.get("/api/state")
def state():
    with lock:
        return {
            "clock": clock(system.now),
            "people": {k: {**p, "offboarded": k in system.offboarded} for k, p in world.PEOPLE.items()},
            "stations": [
                {"id": s.id, **world.STATIONS[s.id], "online": s.online, "stale": s.stale(system.now),
                 "last_sync": clock(s.last_sync), "waiting_upload": len(s.log) - s.uploaded,
                 "log": s.log[-12:]}
                for s in system.stations.values()
            ],
            "grants": [
                {**{k: v for k, v in g.items() if k != "token"}, "expires_at": clock(g["expires"]),
                 "status": "revoked" if g["id"] in system.revocations
                 else "expired" if g["expires"] <= system.now else "live",
                 "token_preview": g["token"][:40] + "..."}
                for g in system.grants.values()
            ],
            "alerts": system.alerts,
            "audit": system.audit[-20:],
            "mesh_policy": system.mesh_policy(),
        }


@app.post("/api/request")
def request_access(body: Ask):
    with lock:
        if len(system.requests) >= 200:
            raise Refused("the demo is full: press Reset")
        return system.ask(body.who, body.text)


@app.post("/api/request/{rid}/approve")
def approve(rid: str, body: Approve):
    with lock:
        return system.approve(rid, body.approver)


@app.post("/api/use")
def use(body: Use):
    with lock:
        if sum(len(s.log) for s in system.stations.values()) >= 500:
            raise Refused("the demo is full: press Reset")
        return system.use(body.grant, body.action)


@app.post("/api/offboard")
def offboard(body: Who):
    with lock:
        return system.offboard(body.who)


@app.post("/api/link")
def link(body: Link):
    with lock:
        system.set_link(body.station, body.online)
        return {"ok": True}


@app.post("/api/advance")
def advance(body: Advance):
    with lock:
        if system.now > 60 * 24 * 30:
            raise HTTPException(409, "the demo clock has run a month: press Reset")
        system.advance(body.minutes)
        return {"clock": clock(system.now)}


@app.post("/api/tamper/{station}")
def tamper(station: str):
    with lock:
        return system.tamper_check(station)


@app.post("/api/evidence")
def evidence_pack(body: Summary, req: Request):
    visitor = req.headers.get("x-forwarded-for", "").split(",")[0].strip()
    with lock:
        snapshot = system
    return evidence.summarise(snapshot, body.use_model, visitor)


@app.get("/api/eval")
def run_eval():
    return evaluate.run()


@app.post("/api/reset")
def reset():
    global system
    with lock:
        system = System()
    return {"ok": True}
