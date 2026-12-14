import threading
import uuid
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from spp import __version__, engine, gateway, seed
from spp.engine import Workspace

STATIC = Path(__file__).parent / "static"
WS: dict[str, Workspace] = {}
SUMMARY: dict[str, dict] = {}
JOBS: dict[str, dict] = {}
MAX_WS = 60
_lock = threading.Lock()

app = FastAPI(title="security-privacy-program-cockpit", version=__version__)


class RiskDecision(BaseModel):
    action: str = Field(pattern="^(treat|accept|transfer)$")
    who: str = Field(default="", max_length=40)
    days: int = Field(default=90, ge=1, le=365)
    note: str = Field(default="", max_length=300)


class Extend(BaseModel):
    reason: str = Field(default="", max_length=300)
    actor: str = Field(default="Privacy lead", max_length=40)


class Actor(BaseModel):
    actor: str = Field(default="Privacy lead", max_length=40)


class Pia(BaseModel):
    owner: str = Field(max_length=40)
    days: int = Field(ge=1, le=365)


class VendorDecision(BaseModel):
    action: str = Field(pattern="^(approve|conditional|reject)$")
    who: str = Field(default="", max_length=40)
    conditions: str = Field(default="", max_length=300)


def _ws(wid: str) -> Workspace:
    if wid not in WS:
        raise HTTPException(404, "unknown workspace; reload the page")
    return WS[wid]


def _try(fn, *a):
    try:
        return fn(*a)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    except KeyError as e:
        raise HTTPException(404, f"unknown id {e}") from e


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return (fwd.split(",")[0].strip() or (request.client.host if request.client else ""))[:64]


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "controls": len(seed.CONTROLS)}


@app.post("/api/ws")
def new_ws() -> dict:
    wid = uuid.uuid4().hex[:10]
    with _lock:
        WS[wid] = Workspace(wid)
        while len(WS) > MAX_WS:
            old = next(iter(WS))
            WS.pop(old)
            SUMMARY.pop(old, None)
    return {"id": wid, "as_of": seed.AS_OF.isoformat(), "appetite": seed.APPETITE, "gateway": bool(gateway.URL)}


@app.get("/api/ws/{wid}/board")
def board(wid: str) -> dict:
    return _ws(wid).board()


@app.get("/api/ws/{wid}/controls")
def controls(wid: str) -> list[dict]:
    return [engine.control_view(c) for c in _ws(wid).controls.values()]


@app.get("/api/ws/{wid}/risks")
def risks(wid: str) -> list[dict]:
    return _ws(wid).risk_list()


@app.post("/api/ws/{wid}/risks/{rid}/decide")
def decide_risk(wid: str, rid: str, b: RiskDecision) -> dict:
    return _try(_ws(wid).decide_risk, rid, b.action, b.who, b.days, b.note)


@app.get("/api/ws/{wid}/dsars")
def dsars(wid: str) -> list[dict]:
    return _ws(wid).dsar_list()


@app.post("/api/ws/{wid}/dsars/{did}/advance")
def advance(wid: str, did: str, b: Actor) -> dict:
    return _try(_ws(wid).advance_dsar, did, b.actor)


@app.post("/api/ws/{wid}/dsars/{did}/extend")
def extend(wid: str, did: str, b: Extend) -> dict:
    return _try(_ws(wid).extend_dsar, did, b.reason, b.actor)


@app.get("/api/ws/{wid}/activities")
def activities(wid: str) -> list[dict]:
    return _ws(wid).activity_list()


@app.post("/api/ws/{wid}/activities/{aid}/pia")
def plan_pia(wid: str, aid: str, b: Pia) -> dict:
    return _try(_ws(wid).plan_pia, aid, b.owner, b.days)


@app.get("/api/ws/{wid}/vendors")
def vendors(wid: str) -> list[dict]:
    return _ws(wid).vendor_list()


@app.post("/api/ws/{wid}/vendors/{vid}/decide")
def decide_vendor(wid: str, vid: str, b: VendorDecision) -> dict:
    return _try(_ws(wid).decide_vendor, vid, b.action, b.who, b.conditions)


@app.get("/api/breach/{sid}")
def breach(sid: str) -> dict:
    return _try(engine.breach_clock, sid)


@app.get("/api/breach")
def breach_scenarios() -> list[dict]:
    return seed.BREACH_SCENARIOS


@app.get("/api/ws/{wid}/audit")
def audit(wid: str) -> dict:
    w = _ws(wid)
    return {"entries": w.audit[::-1], "chain_ok": w.verify_chain()}


def _draft(w: Workspace, visitor: str) -> dict:
    system, prompt = engine.build_prompt(w.board())
    try:
        g = gateway.chat(system, prompt, visitor, max_tokens=110)
    except RuntimeError as e:
        return {"state": "done", "ok": False, "note": f"Model not used: {e}. The memo has no model-drafted summary."}
    meta = {"tier": g["tier"], "label": g["label"], "model": g["model"], "ms": g["ms"]}
    if g["tier"] == "offline":
        return {"state": "done", "ok": False, "model": meta, "note": "The gateway answered from its offline tier (no language model). The memo has no model-drafted summary."}
    ok, why = engine.verify_summary(g["text"].strip(), w.board())
    return {"state": "done", "ok": ok, "model": meta, "text": g["text"].strip(), "check": why,
            "note": "" if ok else f"Draft rejected by the check: {why}. The memo has no model-drafted summary."}


@app.post("/api/ws/{wid}/summary")
def start_summary(wid: str, request: Request) -> dict:
    w = _ws(wid)
    job = uuid.uuid4().hex[:12]
    JOBS[job] = {"state": "pending"}
    while len(JOBS) > 80:
        JOBS.pop(next(iter(JOBS)))
    visitor = _visitor(request)

    def work():
        res = _draft(w, visitor)
        if res.get("ok"):
            SUMMARY[wid] = res
        JOBS[job] = res

    threading.Thread(target=work, daemon=True).start()
    return {"job": job}


@app.get("/api/job/{job}")
def job(job: str) -> dict:
    if job not in JOBS:
        raise HTTPException(404, "unknown job")
    return JOBS[job]


@app.get("/api/ws/{wid}/memo", response_class=PlainTextResponse)
def memo(wid: str) -> str:
    w = _ws(wid)
    s = SUMMARY.get(wid)
    return engine.board_memo(w, s["text"] if s else None)


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
