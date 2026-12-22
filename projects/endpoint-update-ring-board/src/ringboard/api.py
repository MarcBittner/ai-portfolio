import json
import threading
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from . import policy, security, update
from .fleet import Fleet, Refused

STATIC = Path(__file__).with_name("static")
app = FastAPI(title="Endpoint update ring board")
lock = threading.Lock()
state = {"fleet": Fleet()}


class ExceptionIn(BaseModel):
    reason: str = ""
    owner: str = ""
    days: int = 0
    control: str = ""


class AccessIn(BaseModel):
    require: list[str] = []
    mode: str = "report-only"


class PolicyIn(BaseModel):
    text: str


@app.exception_handler(Refused)
def refused(_: Request, exc: Refused):
    return JSONResponse({"error": str(exc)}, status_code=409)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/board")
def board():
    with lock:
        return state["fleet"].board()


@app.post("/api/reset")
def reset():
    with lock:
        state["fleet"] = Fleet()
        return state["fleet"].board()


@app.post("/api/advance")
def advance():
    with lock:
        if state["fleet"].day >= 30:
            raise Refused("The sample ends at day 30. Press Reset sample data.")
        state["fleet"].advance()
        return state["fleet"].board()


@app.post("/api/releases/{platform}/exception")
def exception(platform: str, body: ExceptionIn):
    with lock:
        state["fleet"].add_exception(platform, body.reason, body.owner, body.days, body.control)
        return state["fleet"].board()


@app.post("/api/releases/{platform}/{action}")
def act(platform: str, action: str):
    with lock:
        fleet = state["fleet"]
        if action not in ("promote", "fix", "stop", "resume"):
            raise Refused("Unknown action.")
        getattr(fleet, action)(platform)
        return fleet.board()


@app.get("/api/security")
def secure():
    with lock:
        fleet = state["fleet"]
        return {"controls": security.controls(fleet), "slas": security.slas(fleet), "checks": security.CHECKS}


@app.post("/api/security/escrow")
def escrow():
    with lock:
        return {"fixed": security.escrow_keys(state["fleet"])}


@app.post("/api/security/access")
def access(body: AccessIn):
    with lock:
        return security.conditional_access(state["fleet"], body.require, body.mode)


@app.post("/api/update")
def leadership(request: Request):
    with lock:
        fleet = state["fleet"]
    return update.draft(fleet, request.client.host if request.client else "")


@app.get("/api/policy")
def get_policy():
    return {"text": policy.PATH.read_text()}


@app.post("/api/policy/check")
def check_policy(body: PolicyIn):
    try:
        parsed = json.loads(body.text[:10000])
    except (ValueError, RecursionError) as e:
        return {"ok": False, "errors": [f"Not valid JSON: {e}"]}
    errors = policy.check(parsed)
    return {"ok": not errors, "errors": errors}
