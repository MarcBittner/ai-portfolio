from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from .core import QUERIES, Desk, Refused

app = FastAPI(title="Analytics platform enablement desk")
desk = Desk()
STATIC = Path(__file__).parent / "static"


class Decision(BaseModel):
    decision: str
    approved_by: str = ""


class Grant(BaseModel):
    login: str
    tool: str
    role: str


class Action(BaseModel):
    action: str


@app.exception_handler(Refused)
def refused(_, exc):
    return JSONResponse({"detail": str(exc)}, status_code=409)


@app.exception_handler(KeyError)
def missing(_, exc):
    return JSONResponse({"detail": "not found"}, status_code=404)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/access")
def access():
    return {"requests": desk.query("queue"), "drift": desk.query("drift"),
            "matrix": desk.rows("SELECT * FROM matrix ORDER BY team, tool, role"), "audit": desk.audit()}


@app.post("/api/requests/{request_id}")
def decide(request_id: str, body: Decision):
    return desk.decide(request_id, body.decision, body.approved_by)


@app.post("/api/revoke")
def revoke(body: Grant):
    if not body.login:
        raise HTTPException(422, "login required")
    return desk.revoke(body.login, body.tool, body.role)


@app.get("/api/costs")
def costs():
    return {**desk.costs(), "sql": QUERIES["attribution"]}


@app.get("/api/costs/note")
def cost_note():
    return {"note": desk.cost_note()}


@app.get("/api/triage")
def triage():
    return desk.query("triage")


@app.post("/api/incidents/{incident_id}")
def act(incident_id: str, body: Action):
    return desk.act(incident_id, body.action)


@app.get("/api/adoption")
def adoption():
    return desk.adoption()


@app.post("/api/reset")
def reset():
    desk.reset()
    return {"ok": True}
