import json
import secrets
import threading
from collections import OrderedDict
from pathlib import Path
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import engine, world

app = FastAPI(title="Agent context loop desk", docs_url=None, redoc_url=None)
DESKS: "OrderedDict[str, engine.Desk]" = OrderedDict()
LOCK = threading.Lock()
STATIC = Path(__file__).parent / "static"
Item = Literal["P1", "P2", "P3", "P4", "P5", "F1", "F2", "C1", "C2"]
Env = Literal["dev", "staging", "production"]
Sender = Literal["Engineer A", "Engineer B", "Engineer C", "Engineer D"]


def desk(request: Request, response: Response):
    sid = request.cookies.get("desk", "")
    with LOCK:
        if sid not in DESKS:
            sid = secrets.token_urlsafe(16)
            DESKS[sid] = engine.Desk()
            response.set_cookie("desk", sid, httponly=True, samesite="lax")
        DESKS.move_to_end(sid)
        while len(DESKS) > 300:
            DESKS.popitem(last=False)
        yield DESKS[sid]


@app.exception_handler(ValueError)
def bad(_, exc):
    return JSONResponse({"detail": str(exc)}, status_code=409)


class Run(BaseModel):
    item: Item
    env: Env
    sender: Sender


class Decide(BaseModel):
    yes: bool


class Lesson(BaseModel):
    run: str = Field(max_length=8)
    note: str = Field(default="", max_length=400)


class Proposal(BaseModel):
    title: str = Field(min_length=3, max_length=80)
    instruction: Literal["update_footnote", "replace_all", "tag_pii", "fix_code", "edit_expected"]
    scope: Literal["all", "pricing", "lead-form", "checks"]


class Change(BaseModel):
    action: Literal["switch", "expire", "wrong"]


class Hand(BaseModel):
    item: Item
    picked: list[str] = Field(max_length=4)
    sender: Sender


class Probe(BaseModel):
    tool: Literal["read_file", "edit_file", "deploy"]
    target: str
    env: Env


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/state")
def state(d=Depends(desk)):
    return {**d.view(), "items": {k: {"title": v["title"], "area": v["area"]} for k, v in world.ITEMS.items()}, "engineers": engine.ENGINEERS,
            "envs": engine.ENVS, "instructions": engine.INSTRUCTIONS, "scopes": engine.SCOPES, "suite": world.SUITE, "probe_targets": engine.PROBE_TARGETS}


@app.post("/api/run")
def run(body: Run, d=Depends(desk)):
    return {"id": d.start(body.item, body.env, body.sender)["id"]}


@app.post("/api/run/{rid}/decide")
def decide(rid: str, body: Decide, d=Depends(desk)):
    return {"id": d.decide(rid, body.yes)["id"]}


@app.post("/api/lesson")
def lesson(body: Lesson, d=Depends(desk)):
    return d.lesson(body.run, body.note)


@app.post("/api/propose")
def propose(body: Proposal, d=Depends(desk)):
    return d.propose(body.title, body.instruction, body.scope)


@app.post("/api/entry/{eid}")
def change(eid: str, body: Change, d=Depends(desk)):
    return {"id": d.toggle(eid, body.action)["id"]}


@app.get("/api/suite")
def suite(d=Depends(desk)):
    now, bare = engine.suite(d.entries), engine.suite([])
    return {"rows": [{"item": i, "title": world.ITEMS[i]["title"], "without": bare[i], "now": now[i]} for i in world.SUITE]}


@app.get("/api/hand/{item}")
def hand_open(item: Item, d=Depends(desk)):
    return d.by_hand_open(item)


@app.post("/api/hand")
def hand(body: Hand, d=Depends(desk)):
    return d.by_hand_submit(body.item, body.picked, body.sender)


@app.post("/api/probe")
def probe(body: Probe, d=Depends(desk)):
    if body.target not in engine.PROBE_TARGETS[body.tool]:
        raise HTTPException(422, "unknown target")
    decision, why = d.call("probe", body.tool, body.target, body.env)
    if body.tool == "edit_file" and decision == "allow" and body.target == "offers.json" and body.env != "dev":
        why = "allowed to edit; shipping it needs a person's yes"
    return {"decision": decision, "why": why}


@app.get("/api/report")
def report(rate: float = 90, price: float = 3, d=Depends(desk)):
    if not (0 <= rate <= 1000 and 0 <= price <= 1000):
        raise HTTPException(422, "rate and price must be between 0 and 1000")
    return d.report(rate, price)


def download(data, name):
    return Response(json.dumps(data, indent=2), media_type="application/json", headers={"Content-Disposition": f'attachment; filename="{name}"'})


@app.get("/api/audit.json")
def audit(d=Depends(desk)):
    return download(d.audit, "audit-trail.json")


@app.get("/api/policy.json")
def policy():
    return download(engine.POLICY, "policy.json")


@app.post("/api/reset")
def reset(d=Depends(desk)):
    d.__init__()
    return {"ok": True}
