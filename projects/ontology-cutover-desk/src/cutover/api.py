"""Each visitor gets a private copy of the data, so anything can be approved, changed and reset."""
import threading
import uuid
from collections import OrderedDict
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import agent, ontology, parity, pipeline
from .data import AS_OF, LEGACY_RULES, UNITS

app = FastAPI(title="Ontology cutover desk")
PAGE = Path(__file__).parent / "web" / "index.html"
MAX_VISITORS = 100
visitors: "OrderedDict[str, dict]" = OrderedDict()
lock = threading.RLock()
# The parallel run reads the migrated snapshot, so actions taken afterwards do not show up as gaps.
SNAPSHOT = pipeline.build()


def fresh() -> dict:
    return {"db": pipeline.build(), "rules": set(), "accepted": set(), "audit": [], "queue": {}}


def state(request: Request, response: Response):
    sid = request.cookies.get("sid", "")
    with lock:
        if sid not in visitors:
            sid = uuid.uuid4().hex
            visitors[sid] = fresh()
            while len(visitors) > MAX_VISITORS:
                visitors.popitem(last=False)
            response.set_cookie("sid", sid, httponly=True, samesite="lax")
        visitors.move_to_end(sid)
        return visitors[sid]


class Who(BaseModel):
    role: str = "Viewer"
    unit: str = UNITS[1]


class Act(Who):
    action: str
    serial: str
    holder_id: str = ""


class Ask(Who):
    request: str = Field(min_length=3, max_length=300)


class Approve(Who):
    proposal: str


class Toggle(BaseModel):
    key: str
    on: bool


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def page():
    return FileResponse(PAGE)


@app.get("/api/cutover")
def cutover(s=Depends(state)):
    with lock:
        return {**parity.compare(SNAPSHOT, s["rules"], s["accepted"]), "as_of": AS_OF.isoformat(),
                "rules": [{"key": k, "label": v, "on": k in s["rules"], "formula": f, "note": n, "name": name}
                          for (k, v), (name, f, n) in zip(parity.RULES.items(), LEGACY_RULES)]}


@app.post("/api/rule")
def rule(body: Toggle, s=Depends(state)):
    if body.key not in parity.RULES:
        raise HTTPException(404, "no such rule")
    with lock:
        (s["rules"].add if body.on else s["rules"].discard)(body.key)
        return cutover(s)


@app.post("/api/accept/{serial}")
def accept(serial: str, s=Depends(state)):
    with lock:
        if serial not in parity.compare(SNAPSHOT, s["rules"], s["accepted"])["open_data"]:
            raise HTTPException(409, "nothing to accept for that serial")
        s["accepted"].add(serial)
        s["audit"].append({"role": "Data owner", "unit": "-", "action": "accept_gap", "serial": serial,
                           "result": "row stays quarantined, to be fixed at source", "via": "person"})
        return cutover(s)


@app.get("/api/pipeline")
def pipe(s=Depends(state)):
    with lock:
        return pipeline.report(s["db"])


@app.get("/api/lineage/{serial}/{field}")
def trace(serial: str, field: str, s=Depends(state)):
    with lock:
        if field not in pipeline.LINEAGE or not s["db"].execute(
                "SELECT 1 FROM item WHERE serial = ?", (serial,)).fetchone():
            raise HTTPException(404, "no such field")
        return pipeline.lineage(s["db"], serial, field)


@app.get("/api/objects")
def objects(unit: str = UNITS[1], s=Depends(state)):
    with lock:
        return {"units": UNITS, "roles": list(ontology.ROLES), "actions": ontology.ACTIONS,
                "items": ontology.items(s["db"], unit), "issues": ontology.issues(s["db"], unit),
                "holders": pipeline.rows(s["db"], "SELECT holder_id, name FROM holder WHERE unit = ?", unit),
                "audit": s["audit"][::-1][:30]}


@app.post("/api/action")
def action(body: Act, s=Depends(state)):
    with lock:
        try:
            return ontology.apply(s["db"], s["audit"], body.role, body.unit, body.action, body.serial, body.holder_id)
        except ontology.Refused as why:
            raise HTTPException(409, str(why)) from None


@app.post("/api/agent")
def ask(body: Ask, request: Request, s=Depends(state)):
    with lock:
        issues = ontology.issues(s["db"], body.unit)
    who = request.headers.get("cf-connecting-ip") or (request.client.host if request.client else "")
    out = agent.plan(body.request, issues, who)
    with lock:
        s["queue"] = {}
        for p in out["proposals"]:
            p["id"] = uuid.uuid4().hex[:8]
            s["queue"][p["id"]] = {**p, "unit": body.unit}
    return out


@app.post("/api/approve")
def approve(body: Approve, s=Depends(state)):
    with lock:
        p = s["queue"].get(body.proposal)
        if p is None:
            raise HTTPException(409, "that proposal is no longer waiting")
        try:
            done = ontology.apply(s["db"], s["audit"], body.role, body.unit, p["action"], p["serial"], via="agent")
        except ontology.Refused as why:
            raise HTTPException(409, str(why)) from None
        del s["queue"][body.proposal]
        return done


@app.post("/api/reset")
def reset(s=Depends(state)):
    with lock:
        s.update(fresh())
    return {"ok": True}
