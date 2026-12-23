from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import llm
from .detections import RULES, evaluate
from .hunt import HUNTS
from .hunt import run as run_hunt
from .state import Refused, Workspace

app = FastAPI(title="alert-triage-response-agent")
ws = Workspace()
STATIC = Path(__file__).parent / "static"


class Alert(BaseModel):
    alert_id: str = Field(max_length=120)


class Action(Alert):
    action: str = Field(max_length=60)
    approve: bool = True


class Threshold(BaseModel):
    threshold: int = Field(ge=1, le=100_000)


def _guard(fn, *args):
    try:
        return fn(*args)
    except KeyError:
        raise HTTPException(404, "No such item.") from None
    except Refused as exc:
        raise HTTPException(409, str(exc)) from None


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/state")
def state():
    return {"alerts": ws.alerts(), "log": ws.log[-12:], "model": llm.configured()}


@app.post("/api/reset")
def reset():
    ws.reset()
    return {"ok": True}


@app.post("/api/investigate")
def investigate(body: Alert):
    return _guard(ws.investigate, body.alert_id)


@app.post("/api/action")
def action(body: Action):
    return _guard(ws.act, body.alert_id, body.action, body.approve)


@app.post("/api/incident")
def incident(body: Alert):
    return _guard(ws.incident, body.alert_id)


@app.get("/api/rules")
def rules():
    return [{"id": r.id, "title": r.title, "threshold": ws.deployed.get(r.id, r.threshold), "deployed": r.id in ws.deployed} for r in RULES.values()]


@app.post("/api/rules/{rule_id}/test")
def test_rule(rule_id: str, body: Threshold):
    return _guard(evaluate, rule_id, body.threshold)


@app.post("/api/rules/{rule_id}/ship")
def ship_rule(rule_id: str, body: Threshold):
    return _guard(ws.ship, rule_id, body.threshold)


@app.get("/api/hunts")
def hunts():
    return [{"id": k, "question": v[0]} for k, v in HUNTS.items()]


@app.get("/api/hunts/{hunt_id}")
def hunt(hunt_id: str):
    return _guard(run_hunt, hunt_id, ws.deployed)
