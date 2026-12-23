from collections import deque
from datetime import UTC, datetime
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import assist, gate
from .contract import HOUSEHOLDS, OBJECTS, USERS, WITHHELD
from .design import WORKFLOWS, recommend

app = FastAPI(title="advisory-ai-design-gate")
audit: deque = deque(maxlen=20)


class Step(BaseModel):
    name: str
    free_text: bool
    exact: bool
    client_facing: bool
    platform: bool
    moves_data: bool


class BriefRequest(BaseModel):
    user: str
    household: str


class Controls(BaseModel):
    permissions: bool = True
    screen: bool = True
    checks: bool = True


def log(event: str) -> None:
    audit.appendleft({"at": datetime.now(UTC).strftime("%H:%M:%S UTC"), "event": event})


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/setup")
def setup():
    return {"workflows": {n: [{**s, **recommend(s)} for s in steps] for n, steps in WORKFLOWS.items()},
            "users": list(USERS), "households": list(HOUSEHOLDS), "withheld": WITHHELD,
            "objects": [{"name": k, **v} for k, v in OBJECTS.items()]}


@app.post("/api/recommend")
def api_recommend(step: Step):
    return recommend(step.model_dump())


def known(body: BriefRequest) -> None:
    if body.user not in USERS or body.household not in HOUSEHOLDS:
        raise HTTPException(404, "Unknown user or household")


@app.post("/api/brief")
def api_brief(body: BriefRequest, request: Request):
    known(body)
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    out = assist.brief(body.user, body.household, visitor)
    outcome = "refused" if "refused" in out else f"drafted by {out['source']}"
    log(f"{body.user} asked for {body.household}: {outcome}, {len(out['held'])} items held back")
    return out


@app.post("/api/approve")
def api_approve(body: BriefRequest):
    known(body)
    if body.household not in USERS[body.user]["households"] or USERS[body.user]["role"] != "advisor":
        raise HTTPException(403, "Only the assigned advisor can approve")
    log(f"{body.user} approved the {body.household} letter")
    return {"ok": True}


@app.get("/api/audit")
def api_audit():
    return list(audit)


@app.post("/api/gate")
def api_gate(controls: Controls):
    out = gate.run(controls.model_dump())
    log(f"Release gate: {out['verdict']} ({out['passed']}/{out['total']})")
    return out


@app.get("/")
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")
