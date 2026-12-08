from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import gateway, planner, schema
from .evalset import CASES
from .evaluate import evaluate
from .jsx import dumps
from .sample import GUIDED
from .workspace import ROLES, Proposal, Store, Workspace, diff_lines, view

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="design-to-code-agent", version="0.1.0")
store = Store()


class ProposeIn(BaseModel):
    prompt: str = Field(min_length=3, max_length=300)
    role: str = "designer"
    planner: str = "auto"


class DecideIn(BaseModel):
    accept: list[int] = []


class RoleIn(BaseModel):
    role: str = "designer"


def _role(r: str) -> str:
    if r not in ROLES:
        raise HTTPException(422, f"role must be one of {', '.join(ROLES)}")
    return r


def _proposal(ws: Workspace, pid: str) -> Proposal:
    prop = ws.proposals.get(pid)
    if prop is None:
        raise HTTPException(404, "unknown proposal")
    return prop


def _state(ws: Workspace) -> dict:
    return {
        "source": ws.source,
        "html": view(ws.root),
        "versions": len(ws.stack),
        "audit": ws.audit[-40:],
        "chain_ok": ws.verify_chain(),
    }


def _proposal_view(ws: Workspace, prop: Proposal, accept: list[int]) -> dict:
    tree, skipped, touched = ws.preview(prop, accept)
    return {
        "id": prop.id,
        "prompt": prop.prompt,
        "role": prop.role,
        "planner": {"kind": prop.plan.kind, "tier": prop.plan.tier, "label": prop.plan.label},
        "notes": prop.plan.notes,
        "items": [vars(i) for i in prop.items],
        "accept": accept,
        "skipped": skipped,
        "diff": diff_lines(ws.source, dumps(tree)),
        "before_html": view(ws.root),
        "after_html": view(tree, touched),
    }


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "planner": "auto" if gateway.enabled() else "rules"}


@app.get("/api/workspace")
def workspace(x_session: str = Header("anon")) -> dict:
    return {**_state(store.get(x_session)), "guided": GUIDED, "schema": schema.summary()}


@app.post("/api/propose")
def propose(body: ProposeIn, x_session: str = Header("anon")) -> dict:
    role = _role(body.role)
    ws = store.get(x_session)
    root = ws.root
    if body.planner == "auto" and gateway.enabled():
        plan = planner.plan_model(root, body.prompt, x_session, role)
    else:
        plan = planner.plan_rules(root, body.prompt)
    prop = ws.propose(body.prompt, role, plan)
    accept = [i.index for i in prop.items if i.status == "ok"]
    return _proposal_view(ws, prop, accept)


@app.post("/api/proposals/{pid}/preview")
def preview(pid: str, body: DecideIn, x_session: str = Header("anon")) -> dict:
    ws = store.get(x_session)
    return _proposal_view(ws, _proposal(ws, pid), body.accept)


@app.post("/api/proposals/{pid}/decide")
def decide(pid: str, body: DecideIn, x_session: str = Header("anon")) -> dict:
    ws = store.get(x_session)
    prop = _proposal(ws, pid)
    if prop.decided:
        raise HTTPException(409, "this proposal was already decided")
    outcome = ws.decide(prop, body.accept)
    return {**outcome, **_state(ws)}


@app.post("/api/undo")
def undo(body: RoleIn, x_session: str = Header("anon")) -> dict:
    ws = store.get(x_session)
    done = ws.undo(_role(body.role))
    return {"undone": done, **_state(ws)}


@app.post("/api/reset")
def reset(body: RoleIn, x_session: str = Header("anon")) -> dict:
    ws = store.get(x_session)
    ws.reset(_role(body.role))
    return _state(ws)


@app.get("/api/eval")
def run_eval(planner_kind: str = "rules", x_session: str = Header("anon")) -> dict:
    if planner_kind == "rules":
        return {"planner": "rules", **evaluate()}
    guided = [c for c in CASES if c.prompt in {g["prompt"] for g in GUIDED}]
    rep = evaluate(lambda root, p: planner.plan_model(root, p, x_session), guided)
    return {"planner": "gateway", **rep}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
