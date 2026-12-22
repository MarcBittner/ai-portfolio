from __future__ import annotations

import re
from collections import OrderedDict
from dataclasses import dataclass, field
from pathlib import Path
from threading import Lock
from typing import Annotated

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import FileResponse

from . import llm
from .agent import describe, run_case
from .connectors import TOOLS, Systems
from .playbook import LIMIT_CEILING, OPS, OUTCOMES, WORKFLOWS, Playbook
from .seed import CASES

MAX_VISITORS = 200
STATIC = Path(__file__).parent / "static"

app = FastAPI(title="Payment ops agent builder")


@dataclass
class Agent:
    draft: Playbook
    tested: Playbook | None = None
    published: Playbook | None = None
    version: int = 0
    runs: dict[str, dict] = field(default_factory=dict)


@dataclass
class Workspace:
    systems: Systems = field(default_factory=Systems)
    agents: dict[str, Agent] = field(
        default_factory=lambda: {k: Agent(w["start"].model_copy(deep=True)) for k, w in WORKFLOWS.items()})


_workspaces: OrderedDict[str, Workspace] = OrderedDict()
_lock = Lock()
Visitor = Annotated[str, Header()]


def workspace(x_visitor: Visitor = "shared") -> Workspace:
    if not re.fullmatch(r"[A-Za-z0-9-]{1,64}", x_visitor):
        raise HTTPException(400, "bad visitor id")
    with _lock:
        ws = _workspaces.setdefault(x_visitor, Workspace())
        _workspaces.move_to_end(x_visitor)
        while len(_workspaces) > MAX_VISITORS:
            _workspaces.popitem(last=False)
    return ws


Ws = Annotated[Workspace, Depends(workspace)]


def _agent(ws: Workspace, name: str) -> Agent:
    if name not in ws.agents:
        raise HTTPException(404, "no such workflow")
    return ws.agents[name]


def _view(ws: Workspace, name: str) -> dict:
    agent, flow = ws.agents[name], WORKFLOWS[name]
    return {
        "id": name, "label": flow["label"], "goal": flow["goal"],
        "tools": [{"name": n, "system": TOOLS[n].system, "reads": TOOLS[n].reads, "facts": TOOLS[n].facts,
                   "on": n in agent.draft.lookups} for n in flow["available"]],
        "outcomes": [{"id": o, "label": OUTCOMES[o][0]} for o in flow["outcomes"]],
        "playbook": agent.draft.model_dump(),
        "sentences": [f"If {' and '.join(describe(c) for c in r.when)}: {OUTCOMES[r.then][0].lower()}."
                      for r in agent.draft.rules],
        "can_publish": agent.tested == agent.draft,
        "version": agent.version,
        "draft_differs": agent.published != agent.draft,
        "queue": [{**c, "run": agent.runs.get(c["id"])} for c in CASES[name]["queue"]],
    }


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/state")
def state(ws: Ws) -> dict:
    return {"workflows": [_view(ws, n) for n in WORKFLOWS], "ops": OPS, "limit_ceiling": LIMIT_CEILING,
            "writes": ws.systems.writes}


@app.put("/api/workflows/{name}/playbook")
def save(name: str, playbook: Playbook, ws: Ws) -> dict:
    agent = _agent(ws, name)
    flow = WORKFLOWS[name]
    if set(playbook.lookups) - set(flow["available"]):
        raise HTTPException(422, "that tool is not connected to this workflow")
    if {r.then for r in playbook.rules} - set(flow["outcomes"]):
        raise HTTPException(422, "that outcome does not belong to this workflow")
    agent.draft = playbook
    return _view(ws, name)


@app.post("/api/workflows/{name}/test")
def test(name: str, ws: Ws) -> dict:
    agent = _agent(ws, name)
    results = []
    for case in CASES[name]["test"]:
        run = run_case(agent.draft, case, ws.systems)
        results.append({**run, "expected": case["expected"], "expected_label": OUTCOMES[case["expected"]][0],
                        "passed": run["outcome"] == case["expected"]})
    passed = sum(r["passed"] for r in results)
    agent.tested = agent.draft.model_copy(deep=True) if passed == len(results) else None
    return {"passed": passed, "total": len(results), "results": results, "can_publish": agent.tested is not None}


@app.post("/api/workflows/{name}/publish")
def publish(name: str, ws: Ws) -> dict:
    agent = _agent(ws, name)
    if agent.tested != agent.draft:
        raise HTTPException(409, "run the test cases first; every one must pass on this exact playbook")
    agent.published = agent.draft.model_copy(deep=True)
    agent.version += 1
    return _view(ws, name)


def _execute(ws: Workspace, run: dict) -> None:
    if run["operation"]:
        run["write"] = ws.systems.write(run["system"], run["operation"], run["case_id"], run["write_amount"])
    run["status"] = "done" if run["operation"] else ("with a person" if run["outcome"] == "escalate" else "waiting")


@app.post("/api/workflows/{name}/run")
def run_queue(name: str, ws: Ws) -> dict:
    agent = _agent(ws, name)
    if agent.published is None:
        raise HTTPException(409, "publish the agent first")
    for case in CASES[name]["queue"]:
        if case["id"] in agent.runs:
            continue
        run = run_case(agent.published, case, ws.systems)
        run["version"] = agent.version
        run["note"] = None
        if run["needs_approval"]:
            run["status"] = "needs approval"
        else:
            _execute(ws, run)
        agent.runs[case["id"]] = run
    return _view(ws, name)


def _run(ws: Workspace, name: str, case_id: str) -> dict:
    run = _agent(ws, name).runs.get(case_id)
    if run is None:
        raise HTTPException(404, "that case has not been run")
    return run


@app.post("/api/workflows/{name}/cases/{case_id}/{decision}")
def decide(name: str, case_id: str, decision: str, ws: Ws,
           x_visitor: Visitor = "shared") -> dict:
    run = _run(ws, name, case_id)
    if decision == "note":
        run["note"] = llm.case_note(run, x_visitor)
    elif decision in ("approve", "reject"):
        with _lock:
            if run["status"] != "needs approval":
                raise HTTPException(409, f"this case is {run['status']}")
            if decision == "approve":
                _execute(ws, run)
            else:
                run["status"] = "rejected"
    else:
        raise HTTPException(404, "unknown action")
    return run


@app.post("/api/reset")
def reset(x_visitor: Visitor = "shared") -> dict:
    with _lock:
        _workspaces.pop(x_visitor, None)
    return {"ok": True}
