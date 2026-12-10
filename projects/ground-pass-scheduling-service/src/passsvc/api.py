import os
import secrets
from collections import OrderedDict
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import data, evaluation, gateway, parse, scheduler, transport
from .store import Store

app = FastAPI(title="Ground pass scheduling service", version="0.1.0")
_stores: OrderedDict[str, Store] = OrderedDict()
INDEX = Path(__file__).parent / "static" / "index.html"


def mission_for(x_api_key: str = Header(default="")) -> str:
    for mid, m in data.MISSIONS.items():
        if secrets.compare_digest(x_api_key.encode(), m["key"].encode()):
            return mid
    raise HTTPException(401, "missing or unknown x-api-key")


def store_for(x_visitor_id: str = Header(default="anon")) -> Store:
    vid = x_visitor_id[:64]
    if vid not in _stores:
        _stores[vid] = Store()
        while len(_stores) > 200:
            _stores.popitem(last=False)
    _stores.move_to_end(vid)
    return _stores[vid]


class Request(BaseModel):
    text: str = Field(min_length=3, max_length=400)
    use_model: bool = False


@app.get("/health")
def health():
    return {"ok": True, "model_configured": bool(gateway.URL)}


@app.get("/")
def index():
    return FileResponse(INDEX)


@app.get("/api/missions")
def missions():
    return [{"id": mid, **m} for mid, m in data.MISSIONS.items()]


@app.get("/api/passes")
def passes(mission: str = Depends(mission_for)):
    own = data.MISSIONS[mission]["satellites"]
    return [{**p, "capacity_gb": data.capacity_gb(p)} for p in data.PASSES if p["satellite"] in own]


@app.post("/api/requests")
def create_request(body: Request, mission: str = Depends(mission_for), store: Store = Depends(store_for),
                   x_visitor_id: str = Header(default="anon")):
    reader = {"source": "rules", "note": "model switched off", "corrections": []}
    req = parse.rules(body.text)
    if body.use_model:
        try:
            reply = gateway.chat(parse.SYSTEM, body.text, os.path.basename(x_visitor_id)[:64], max_tokens=80)
            req, corrections = parse.reconcile(parse.from_model(reply["text"]), body.text)
            reader = {"source": "model", "tier": reply["tier"], "label": reply["label"], "model": reply["model"],
                      "ms": reply["ms"], "corrections": corrections}
        except (RuntimeError, ValueError, KeyError, TypeError) as e:
            reader["note"] = f"model not used ({e}); the built-in rules read the request"
    shown = {**req, "deadline": data.hhmm(req["deadline"]) if req["deadline"] is not None else None}
    issues = parse.problems(req, mission)
    if issues:
        store.audit(mission, "request rejected", " ".join(issues))
        raise HTTPException(422, {"problems": issues, "read_as": shown, "reader": reader})
    result = scheduler.plan(req, store.all_bookings())
    plan_id = secrets.token_hex(4)
    store.plans[plan_id] = {"mission": mission, "request": req, "plan": result, "state": "proposed"}
    store.audit(mission, "plan proposed", f"{plan_id}: {req['satellite']} {req['volume_gb']} GB by {shown['deadline']}")
    return {"plan_id": plan_id, "read_as": shown, "reader": reader, **result}


def _own_plan(store: Store, mission: str, plan_id: str) -> dict:
    p = store.plans.get(plan_id)
    if not p or p["mission"] != mission:
        raise HTTPException(404, "no such plan in this mission")
    return p


@app.post("/api/plans/{plan_id}/approve")
def approve(plan_id: str, mission: str = Depends(mission_for), store: Store = Depends(store_for)):
    with store.lock:
        p = _own_plan(store, mission, plan_id)
        if p["state"] != "proposed":
            raise HTTPException(409, f"plan is already {p['state']}")
        if not p["plan"]["feasible"]:
            raise HTTPException(409, "plan does not carry all the data by the deadline")
        try:
            store.book(mission, p["plan"]["contacts"])
        except ValueError as e:
            raise HTTPException(409, str(e)) from e
        p["state"] = "booked"
    store.audit(mission, "plan approved", f"{plan_id}: {len(p['plan']['contacts'])} antenna contacts booked")
    return {"plan_id": plan_id, "state": "booked", "bookings": store.bookings(mission)}


@app.post("/api/plans/{plan_id}/downlink")
def downlink(plan_id: str, mission: str = Depends(mission_for), store: Store = Depends(store_for)):
    p = _own_plan(store, mission, plan_id)
    if p["state"] == "proposed":
        raise HTTPException(409, "approve the plan before running the downlink")
    result = transport.run(p["plan"]["contacts"], p["request"]["volume_gb"])
    p["state"] = "run"
    store.audit(mission, "downlink " + result["status"].split(":")[0], f"{plan_id}: {result['received']}/{result['segments']} segments")
    return result


@app.get("/api/bookings")
def bookings(mission: str = Depends(mission_for), store: Store = Depends(store_for)):
    return store.bookings(mission)


@app.get("/api/audit")
def audit(mission: str = Depends(mission_for), store: Store = Depends(store_for)):
    return store.trail(mission)


@app.get("/api/eval")
def evaluate():
    return evaluation.run()
