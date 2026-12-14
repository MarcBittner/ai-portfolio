from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import llm
from .agent import SCENARIOS, Desk
from .data import ROLES, TICKETS
from .runtime import Denied

app = FastAPI(title="governed-knowledge-desk", version="0.1.0")
STATIC = Path(__file__).parent / "static"
desk = Desk()


def _visitor(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (req.client.host if req.client else "")


class RunReq(BaseModel):
    ticket: str


class ItemReq(BaseModel):
    item: str
    approver: str = Field(default="Support lead", max_length=60)


class MetricReq(BaseModel):
    question: str = Field(min_length=3, max_length=200)
    role: str = "support"


class SqlReq(BaseModel):
    sql: str = Field(min_length=3, max_length=400)
    role: str = "support"


class ChangeReq(BaseModel):
    scenario: str


class EvalReq(BaseModel):
    permissions: bool = True
    conflicts: bool = True


class ToolReq(BaseModel):
    role: str
    tool: str


def _role(r: str) -> str:
    if r not in ROLES:
        raise HTTPException(404, f"unknown role {r}")
    return r


def _item(rid: str) -> dict[str, Any]:
    try:
        return desk.get(rid)
    except KeyError:
        raise HTTPException(404, f"unknown item {rid}") from None


@app.get("/health")
def health() -> dict[str, Any]:
    return {"ok": True, "llm_gateway": llm.enabled()}


@app.get("/api/overview")
def overview() -> dict[str, Any]:
    return {**desk.overview(), "tickets": [{k: t[k] for k in ("id", "kind", "role", "who", "text")} for t in TICKETS],
            "scenarios": {k: v["label"] for k, v in SCENARIOS.items()}}


@app.get("/api/queue")
def queue() -> dict[str, Any]:
    return {"items": desk.items, "effects": desk.conn.effects}


@app.post("/api/run")
def run(req: RunReq) -> dict[str, Any]:
    try:
        return desk.run_ticket(req.ticket)
    except KeyError:
        raise HTTPException(404, f"unknown ticket {req.ticket}") from None


@app.post("/api/approve")
def approve(req: ItemReq) -> dict[str, Any]:
    _item(req.item)
    try:
        return desk.approve(req.item, req.approver)
    except Denied as e:
        raise HTTPException(409, str(e)) from None


@app.post("/api/reject")
def reject(req: ItemReq) -> dict[str, Any]:
    _item(req.item)
    try:
        return desk.reject(req.item)
    except Denied as e:
        raise HTTPException(409, str(e)) from None


@app.post("/api/write-without-approval")
def write_no_approval(req: ItemReq) -> dict[str, str]:
    _item(req.item)
    return {"result": desk.try_unapproved_write(req.item)}


@app.post("/api/tool")
def tool(req: ToolReq) -> dict[str, str]:
    return {"result": desk.try_foreign_tool(_role(req.role), req.tool)}


@app.post("/api/metric")
def metric(req: MetricReq) -> dict[str, Any]:
    return desk.metric(req.question, _role(req.role))


@app.post("/api/sql")
def sql(req: SqlReq) -> dict[str, Any]:
    return desk.sql(req.sql, _role(req.role))


@app.post("/api/change")
def change(req: ChangeReq) -> dict[str, Any]:
    if req.scenario not in SCENARIOS:
        raise HTTPException(404, f"unknown scenario {req.scenario}")
    return desk.change(req.scenario)


@app.post("/api/redraft")
def redraft(req: ItemReq) -> dict[str, Any]:
    _item(req.item)
    return desk.redraft(req.item)


@app.post("/api/model-draft")
def model_draft(req: ItemReq, request: Request) -> dict[str, Any]:
    _item(req.item)
    try:
        return desk.model_draft(req.item, _visitor(request))
    except llm.LimitReached:
        raise HTTPException(429, "model limit reached; the rule-based draft stays") from None


@app.post("/api/eval")
def evaluate(req: EvalReq) -> dict[str, Any]:
    return desk.evaluate({"permissions": req.permissions, "conflicts": req.conflicts})


@app.get("/api/audit")
def audit() -> dict[str, Any]:
    return {"entries": desk.audit.entries, "verify": desk.audit.verify()}


@app.post("/api/audit/tamper")
def tamper() -> dict[str, Any]:
    copy = [dict(e) for e in desk.audit.entries]
    if copy:
        copy[len(copy) // 2]["ok"] = not copy[len(copy) // 2]["ok"]
    from .runtime import Audit
    a = Audit()
    a.entries = copy
    return {"verify_on_edited_copy": a.verify()}


@app.post("/api/reset")
def reset() -> dict[str, bool]:
    global desk
    desk = Desk()
    return {"ok": True}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
