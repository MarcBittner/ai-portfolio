import copy
import threading
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import catalog, logic, ticket

app = FastAPI(title="platform-request-pr-desk")
LOCK = threading.Lock()
STATIC = Path(__file__).parent / "static"
STATE: dict = {}
LIMIT = 40


class Fields(BaseModel):
    team: Literal["claims", "policy", "billing", "broker"]
    item: Literal["storage", "access", "service"]
    cloud: Literal["aws", "azure", "gcp"]
    env: Literal["dev", "test", "prod"]
    data_class: Literal["internal", "sox", "pci"] = "internal"
    level: Literal["read", "write", "admin"] = "read"
    name: str = Field(min_length=2, max_length=20, pattern=r"^[a-z][a-z0-9-]*$")
    public: bool = False
    owner_tag: bool = True
    urgent: bool = False


class Approval(BaseModel):
    by: str


class Ticket(BaseModel):
    text: str = Field(min_length=5, max_length=600)


def build(f: Fields, rid: str, requester: str) -> dict:
    if f.cloud not in catalog.ITEMS[f.item]["clouds"]:
        raise HTTPException(422, f"{catalog.ITEMS[f.item]['label']} is offered on AWS only.")
    r = {**f.model_dump(), "id": rid, "requester": requester, "created": logic.now(),
         "approvals": [], "pr": None, "checks": [], "status": "New"}
    r["triage"] = logic.triage(r)
    return r


def open_pr(r: dict) -> None:
    r["pr"] = logic.terraform(r)
    r["checks"] = logic.checks(r)
    r["approvals"] = []
    if not all(c["ok"] for c in r["checks"]):
        r["status"] = "Checks failed"
    else:
        r["status"] = "Waiting for approval" if logic.missing_approvals(r) else "Ready to merge"


def approve_one(r: dict, by: str) -> None:
    if by not in catalog.APPROVERS and by != r["requester"]:
        raise HTTPException(422, "Unknown approver.")
    if by == r["requester"]:
        raise HTTPException(409, "Refused: the requester cannot approve their own change.")
    group = by.split(":")[0]
    if group not in logic.missing_approvals(r):
        raise HTTPException(409, f"No {group} approval is waiting on this request.")
    r["approvals"].append({"by": by, "at": logic.now()})
    if not logic.missing_approvals(r):
        r["status"] = "Ready to merge"


def merge_one(r: dict) -> None:
    previous = STATE["ledger"][-1]["sha256"] if STATE["ledger"] else ""
    STATE["ledger"].append(logic.evidence(r, previous))
    r["status"] = "Merged"


SEED = [
    ("billing", "access", "aws", "prod", "pci", "write", "card-settle", True, "Dana Ortiz"),
    ("claims", "storage", "aws", "prod", "pci", "read", "claim-photos", False, "Priya Nair"),
    ("policy", "service", "aws", "prod", "internal", "read", "quote-api", False, "Marcus Lee"),
    ("broker", "access", "azure", "test", "internal", "admin", "portal-ops", False, "Sam Okafor"),
    ("claims", "storage", "gcp", "dev", "internal", "read", "model-scratch", False, "Priya Nair"),
    ("billing", "storage", "azure", "prod", "sox", "read", "ledger-export", False, "Dana Ortiz"),
]


def reset() -> None:
    STATE.clear()
    STATE.update(requests={}, ledger=[], next=1001)
    for team, item, cloud, env, data, level, name, urgent, who in SEED:
        add(Fields(team=team, item=item, cloud=cloud, env=env, data_class=data, level=level, name=name,
                   urgent=urgent), who)
    done = STATE["requests"]["REQ-1006"]
    open_pr(done)
    for by in (catalog.APPROVERS[0], catalog.APPROVERS[2]):
        approve_one(done, by)
    merge_one(done)


def add(f: Fields, requester: str) -> dict:
    rid = f"REQ-{STATE['next']}"
    r = build(f, rid, requester)
    STATE["next"] += 1
    STATE["requests"][rid] = r
    return r


def view(r: dict) -> dict:
    out = copy.deepcopy(r)
    out["required"] = logic.required_approvals(r)
    out["missing"] = logic.missing_approvals(r) if r["status"] == "Waiting for approval" else []
    out["evidence"] = next((e for e in STATE["ledger"] if e["change_id"] == r["id"]), None)
    return out


def get(rid: str) -> dict:
    if rid not in STATE["requests"]:
        raise HTTPException(404, "No such request. Press Reset sample data.")
    return STATE["requests"][rid]


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/catalog")
def get_catalog():
    return {"clouds": catalog.CLOUDS, "envs": catalog.ENVS, "data_classes": catalog.DATA_CLASSES,
            "items": catalog.ITEMS, "levels": catalog.LEVELS, "teams": catalog.TEAMS,
            "approvers": catalog.APPROVERS}


@app.get("/api/requests")
def requests():
    with LOCK:
        rows = sorted(STATE["requests"].values(), key=lambda r: (r["status"] == "Merged", r["triage"]["priority"]))
        return {"requests": [view(r) for r in rows], "ledger_ok": logic.chain_ok(STATE["ledger"])}


@app.post("/api/requests")
def create(f: Fields):
    with LOCK:
        if len(STATE["requests"]) >= LIMIT:
            raise HTTPException(409, "The demo queue is full. Press Reset sample data.")
        return view(add(f, catalog.TEAMS[f.team]["lead"]))


@app.put("/api/requests/{rid}")
def update(rid: str, f: Fields):
    with LOCK:
        old = get(rid)
        if old["status"] == "Merged":
            raise HTTPException(409, "Merged changes cannot be edited. Raise a new request.")
        r = build(f, rid, old["requester"])
        r["created"] = old["created"]
        STATE["requests"][rid] = r
        return view(r)


@app.post("/api/requests/{rid}/pull-request")
def pull_request(rid: str):
    with LOCK:
        r = get(rid)
        if r["status"] == "Merged":
            raise HTTPException(409, "Already merged.")
        open_pr(r)
        return view(r)


@app.post("/api/requests/{rid}/approve")
def approve(rid: str, a: Approval):
    with LOCK:
        r = get(rid)
        if r["status"] != "Waiting for approval":
            raise HTTPException(409, f"Nothing to approve: status is '{r['status']}'.")
        approve_one(r, a.by)
        return view(r)


@app.post("/api/requests/{rid}/merge")
def merge(rid: str):
    with LOCK:
        r = get(rid)
        if r["status"] != "Ready to merge":
            raise HTTPException(409, f"Cannot merge: status is '{r['status']}'.")
        merge_one(r)
        return view(r)


@app.post("/api/ticket")
def read_ticket(t: Ticket):
    fields, how = ticket.read(t.text)
    return {"fields": fields, "read_by": how}


@app.post("/api/reset")
def do_reset():
    with LOCK:
        reset()
    return {"ok": True}


reset()
