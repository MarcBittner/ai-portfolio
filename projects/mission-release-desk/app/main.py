import secrets
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import rules

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
MAX_DESKS = 300
desks: "OrderedDict[str, dict]" = OrderedDict()
ROLES = {"operator": "Operator", "lead": "Flight lead"}


class Point(BaseModel):
    x: float = Field(ge=0, le=rules.SIZE, allow_inf_nan=False)
    y: float = Field(ge=0, le=rules.SIZE, allow_inf_nan=False)
    alt: int = Field(ge=20, le=500)


class Plan(BaseModel):
    aircraft: str
    waypoints: list[Point] = Field(max_length=20)


class Action(BaseModel):
    action: str
    role: str
    reason: str = Field(default="", max_length=200)


def view(desk_id, desk):
    result = rules.check(desk["aircraft"], desk["waypoints"])
    return {"id": desk_id, **{k: desk[k] for k in ("aircraft", "waypoints", "status", "log")},
            "version": rules.digest(desk["aircraft"], desk["waypoints"]), "result": result}


def find(desk_id):
    if desk_id not in desks:
        raise HTTPException(404, "This desk has expired. Reload the page.")
    desks.move_to_end(desk_id)
    return desks[desk_id]


def note(desk, text):
    desk["log"] = [text, *desk["log"]][:30]


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/range")
def range_data():
    return {"home": rules.HOME, "size": rules.SIZE, "restricted": rules.RESTRICTED, "hills": rules.HILLS,
            "aircraft": rules.AIRCRAFT, "link_km": rules.LINK_KM}


@app.post("/api/desks")
def new_desk():
    desk_id = secrets.token_urlsafe(9)
    desks[desk_id] = {"aircraft": "KT-1", "waypoints": [], "status": "draft", "log": [], "approved": None}
    while len(desks) > MAX_DESKS:
        desks.popitem(last=False)
    return view(desk_id, desks[desk_id])


@app.put("/api/desks/{desk_id}/plan")
def save_plan(desk_id: str, plan: Plan):
    desk = find(desk_id)
    if plan.aircraft not in rules.AIRCRAFT:
        raise HTTPException(422, "aircraft: unknown aircraft")
    waypoints = [p.model_dump() for p in plan.waypoints]
    if (plan.aircraft, waypoints) != (desk["aircraft"], desk["waypoints"]):
        if desk["status"] != "draft":
            note(desk, f"Plan changed: {desk['status']} state voided, back to draft")
        desk.update(aircraft=plan.aircraft, waypoints=waypoints, status="draft", approved=None)
    return view(desk_id, desk)


@app.post("/api/desks/{desk_id}/act")
def act(desk_id: str, body: Action):
    desk = find(desk_id)
    steps = {"submit": ("operator", "draft"), "approve": ("lead", "submitted"),
             "return": ("lead", "submitted"), "release": ("operator", "approved")}
    if body.action not in steps or body.role not in ROLES:
        raise HTTPException(422, "action: unknown action or role")
    role, needed = steps[body.action]
    if body.role != role:
        raise HTTPException(403, f"Only the {ROLES[role].lower()} can {body.action} a plan")
    if desk["status"] != needed:
        raise HTTPException(409, f"A plan can be {body.action}ed only when it is {needed}; it is {desk['status']}")
    version = rules.digest(desk["aircraft"], desk["waypoints"])
    result = rules.check(desk["aircraft"], desk["waypoints"])
    failed = [c["title"] for c in result["checks"] if not c["ok"]]
    if body.action != "return" and failed:
        raise HTTPException(409, "Blocked by failed checks: " + "; ".join(failed))
    if body.action == "return":
        if not body.reason.strip():
            raise HTTPException(422, "reason: say why the plan goes back")
        desk["status"] = "draft"
        note(desk, f"Flight lead returned {version}: {body.reason.strip()}")
    elif body.action == "submit":
        desk["status"] = "submitted"
        note(desk, f"Operator submitted {version}")
    elif body.action == "approve":
        desk.update(status="approved", approved=version)
        note(desk, f"Flight lead approved {version}")
    else:
        if desk["approved"] != version:
            raise HTTPException(409, "The approval belongs to another version of this plan")
        desk["status"] = "released"
        note(desk, f"Operator released {version} to {desk['aircraft']} (simulated, nothing is flown)")
    return view(desk_id, desk)


app.mount("/", StaticFiles(directory=Path(__file__).parent / "static", html=True), name="static")
