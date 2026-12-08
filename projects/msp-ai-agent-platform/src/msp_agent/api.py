from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import llm
from .analyze import analyze
from .config import build_config, validate
from .data import TENANTS, TOOLS, get_tenant, summary
from .diagnose import diagnose, narrate
from .evaluate import run as run_eval
from .gate import Runtime, route, valid_proposal

app = FastAPI(title="msp-ai-agent-platform", version="0.1.0")
STATIC = Path(__file__).parent / "static"
RT = Runtime()


def _visitor(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (req.client.host if req.client else "")


def _tenant(tid: str) -> dict[str, Any]:
    try:
        return get_tenant(tid)
    except KeyError:
        raise HTTPException(404, f"unknown tenant {tid}") from None


class TenantReq(BaseModel):
    tenant: str


class DiagnoseReq(BaseModel):
    tenant: str = "lakeside"
    log: str | None = Field(default=None, max_length=8000)
    use_llm: bool = False


class TicketReq(BaseModel):
    tenant: str
    ticket_id: str = "T-adhoc"
    text: str = Field(max_length=600)
    use_llm: bool = False


class DecideReq(BaseModel):
    approve: bool
    who: str = "customer admin"


def model_route(t: dict[str, Any], text: str, visitor: str) -> tuple[dict[str, Any] | None, str]:
    """Ask the model for a tool call; keep it only if it names a real tool and real users, devices and mailboxes."""
    d = t["directory"]
    sys_p = ("Pick ONE tool call for the ticket. Reply with JSON only: {\"tool\": ..., \"args\": {...}}. Tools: "
             + ", ".join(TOOLS) + f". Users: {[u['upn'] for u in d['users']]}. Mailboxes: {d['mailboxes']}. Devices: {d['devices']}.")
    try:
        reply = llm.chat(sys_p, text, visitor, max_tokens=120)
    except llm.LimitReached:
        return None, "offline rules (free model limit reached)"
    if reply is None:
        return None, llm.source_label(None)
    m = re.search(r"\{.*\}", reply.text, re.S)
    try:
        cand = json.loads(m.group(0)) if m else None
    except ValueError:
        cand = None
    if cand and valid_proposal(t, cand):
        base = route(t, text)
        return {**base, "tool": cand["tool"], "args": cand.get("args", {})}, llm.source_label(reply)
    return None, llm.source_label(reply, used_fallback=True)


@app.get("/health")
def health() -> dict[str, Any]:
    return {"ok": True, "llm_gateway": llm.enabled()}


@app.get("/api/tenants")
def tenants() -> list[dict[str, Any]]:
    return [summary(t) for t in TENANTS.values()]


@app.get("/api/tenants/{tid}")
def tenant(tid: str) -> dict[str, Any]:
    t = _tenant(tid)
    return summary(t) | {"transcript": t["transcript"], "tickets": [{"id": k["id"], "text": k["text"]} for k in t["tickets"]],
                         "users": [u["upn"] for u in t["directory"]["users"]]}


@app.post("/api/analyze")
def analyze_ep(req: TenantReq) -> dict[str, Any]:
    return analyze(_tenant(req.tenant))


@app.post("/api/generate")
def generate(req: TenantReq) -> dict[str, Any]:
    t = _tenant(req.tenant)
    cfg = build_config(t)
    v = validate(t, cfg)
    return {"artifact": cfg if v["ready"] else None, "draft": cfg, "validation": v, "status": "ready" if v["ready"] else "blocked"}


@app.post("/api/diagnose")
def diagnose_ep(req: DiagnoseReq, request: Request) -> dict[str, Any]:
    t = _tenant(req.tenant)
    log = req.log if req.log is not None else "\n".join(t["logs"])
    res = diagnose(t, log)
    try:
        note = narrate(res, _visitor(request)) if req.use_llm and llm.enabled() else {
            "text": f"{res['meaning']} {res['fix']}", "source": llm.source_label(None)}
    except llm.LimitReached:
        note = {"text": f"{res['meaning']} {res['fix']}", "source": "offline rules (free model limit reached)"}
    return {"log": log, **res, "explain": note}


@app.post("/api/ticket")
def ticket(req: TicketReq, request: Request) -> dict[str, Any]:
    t = _tenant(req.tenant)
    cfg = build_config(t)
    call, src = None, llm.source_label(None)
    if req.use_llm and llm.enabled():
        call, src = model_route(t, req.text, _visitor(request))
    call = call or route(t, req.text)
    out = RT.handle(t, cfg, req.ticket_id, req.text, call)
    out["routed_by"] = src
    out["gate_config_ready"] = validate(t, cfg)["ready"]
    return out


@app.get("/api/approvals")
def approvals() -> list[dict[str, Any]]:
    return list(RT.pending.values())


@app.post("/api/approvals/{pid}")
def approve(pid: str, req: DecideReq) -> dict[str, Any]:
    if pid not in RT.pending:
        raise HTTPException(404, "unknown approval")
    return RT.decide_approval(pid, req.approve, req.who)


@app.get("/api/audit")
def audit() -> dict[str, Any]:
    return {"entries": RT.audit[-40:], "total": len(RT.audit), "chain_ok": RT.chain_ok()}


@app.get("/api/eval")
def eval_ep() -> dict[str, Any]:
    return run_eval()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
