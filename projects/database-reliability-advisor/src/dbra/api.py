"""FastAPI service: investigations, the read tools, index advice, approvals and the static
notebook UI. State is in memory and rebuilt on start."""

from __future__ import annotations

import time
import uuid
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from dbra import __version__, evaluate, llm, narrate, planner, skills, tools
from dbra.agent import ACTION_TEXT, fleet_for, investigate
from dbra.fleet import SCENARIOS

STATIC = Path(__file__).parent / "static"
MAX_INVESTIGATIONS = 200

app = FastAPI(title="database-reliability-advisor", version=__version__)
_inv: OrderedDict[str, dict] = OrderedDict()
_audit: list[dict] = []
_eval_cache: dict = {}


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


def _get(inv_id: str) -> dict:
    if inv_id not in _inv:
        raise HTTPException(404, "unknown investigation")
    return _inv[inv_id]


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "scenarios": len(SCENARIOS),
            "gateway": llm.configured()}


@app.get("/api/scenarios")
def scenarios() -> list[dict]:
    return [{"id": s.id, "title": s.title, "blurb": s.blurb, "host": s.alert_host,
             "signal": s.alert_signal, "guided": s.guided} for s in SCENARIOS.values()]


class StartReq(BaseModel):
    scenario: str
    seed: int = 0


@app.post("/api/investigations")
def start(req: StartReq) -> dict:
    if req.scenario not in SCENARIOS:
        raise HTTPException(404, f"unknown scenario {req.scenario!r}")
    inv = investigate(req.scenario, req.seed % 1000)
    inv["id"] = "inv-" + uuid.uuid4().hex[:8]
    _inv[inv["id"]] = inv
    while len(_inv) > MAX_INVESTIGATIONS:
        _inv.popitem(last=False)
    return inv


@app.get("/api/investigations/{inv_id}")
def get_investigation(inv_id: str) -> dict:
    return _get(inv_id)


@app.get("/api/investigations/{inv_id}/cells/{cell_id}")
def get_cell(inv_id: str, cell_id: str) -> dict:
    for c in _get(inv_id)["cells"]:
        if c["id"] == cell_id:
            return c
    raise HTTPException(404, "unknown cell")


@app.post("/api/investigations/{inv_id}/narrate")
def narrate_inv(inv_id: str, request: Request) -> dict:
    inv = _get(inv_id)
    inv["narrative"] = narrate.narrate(inv, _visitor(request))
    return inv["narrative"]


@app.post("/api/investigations/{inv_id}/index-advice")
def index_advice(inv_id: str, request: Request) -> dict:
    inv = _get(inv_id)
    p = inv["proposal"]
    if p is None or p["kind"] != "create_index":
        raise HTTPException(409, "this investigation proposes no index")
    if p["status"] != "pending":
        raise HTTPException(409, f"action already {p['status']}")
    adv = narrate.advise_index(p["fingerprint"], _visitor(request))
    cols = adv["columns"]
    p.update(fix=",".join(cols), sql=planner.ddl(p["table"], cols),
             text=ACTION_TEXT["create_index"].format(table=p["table"], cols=", ".join(cols)),
             index_source=adv["label"], plan={"before": adv["before"], "after": adv["after"],
                                              "gain": adv["gain"]})
    return {**adv, "proposal": p}


class ToolReq(BaseModel):
    scenario: str
    seed: int = 0
    spec: dict


@app.post("/api/tools")
def run_tool(req: ToolReq) -> dict:
    if req.scenario not in SCENARIOS:
        raise HTTPException(404, f"unknown scenario {req.scenario!r}")
    try:
        return tools.run(fleet_for(req.scenario, req.seed % 1000), req.spec)
    except tools.ToolError as exc:
        raise HTTPException(422, str(exc)) from exc


def _decide(inv_id: str, decision: str) -> dict:
    inv = _get(inv_id)
    p = inv["proposal"]
    if p is None:
        raise HTTPException(409, "this investigation proposes no action")
    if p["status"] != "pending":
        raise HTTPException(409, f"action already {p['status']}")
    p["status"] = "executed (simulated)" if decision == "approve" else "rejected"
    entry = {"at": int(time.time()), "investigation": inv_id, "action": p["kind"],
             "target": p["target"], "decision": decision, "actor": "visitor",
             "status": p["status"], "statement": p.get("sql") or p["text"]}
    _audit.append(entry)
    return {"proposal": p, "audit": entry}


@app.post("/api/investigations/{inv_id}/approve")
def approve(inv_id: str) -> dict:
    return _decide(inv_id, "approve")


@app.post("/api/investigations/{inv_id}/reject")
def reject(inv_id: str) -> dict:
    return _decide(inv_id, "reject")


@app.get("/api/audit")
def audit() -> list[dict]:
    return _audit[-50:]


@app.get("/api/skills")
def list_skills() -> list[dict]:
    return [{k: v for k, v in s.items() if k != "sections"} | {
        "sections": [x["heading"] for x in s["sections"]]} for s in skills.load().values()]


@app.get("/api/skills/{skill_id}")
def get_skill(skill_id: str) -> dict:
    if skill_id not in skills.load():
        raise HTTPException(404, "unknown skill")
    return skills.load()[skill_id]


@app.get("/api/eval")
def get_eval() -> dict:
    if not _eval_cache:
        _eval_cache.update(evaluate.run())
    return _eval_cache


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
