from __future__ import annotations

import asyncio
import json
import time
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import llm, signing
from .backend import Backend
from .data import ACCOUNTS, PROMPTS, SAMPLE_EVENTS, SPEC
from .evaluate import run_all
from .kit import build_kit
from .planner import EVENTS, TOOLS, plan_model, plan_offline
from .tools import spec_gaps
from .workflow import access_test, run, validate

app = FastAPI(title="api-to-mcp-workflow-builder", version="0.1.0")
STATIC = Path(__file__).parent / "static"
DEMO_SECRET = "demo-signing-secret-not-real"


def _visitor(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (req.client.host if req.client else "")


class PlanReq(BaseModel):
    prompt: str = Field(max_length=500)
    use_llm: bool = False


class RunReq(BaseModel):
    workflow: dict[str, Any]
    event: str = "order.delayed"
    signature: str = "valid"
    approve_writes: bool = False


class WfReq(BaseModel):
    workflow: dict[str, Any]
    event: str = "order.delayed"
    gaps: list[dict[str, str]] = []


def _checked(wf: dict[str, Any]) -> dict[str, Any]:
    errs = validate(wf, TOOLS, EVENTS)
    if errs:
        raise HTTPException(422, "; ".join(errs))
    return wf


@app.get("/health")
def health() -> dict[str, Any]:
    return {"ok": True, "llm_gateway": llm.enabled()}


@app.get("/api/spec")
def spec() -> dict[str, Any]:
    return {"title": SPEC["info"]["title"], "tools": TOOLS, "events": EVENTS,
            "spec_gaps": spec_gaps(SPEC), "prompts": PROMPTS, "samples": SAMPLE_EVENTS,
            "accounts": {k: v["name"] for k, v in ACCOUNTS.items()}}


@app.post("/api/plan")
def plan(req: PlanReq, request: Request) -> dict[str, Any]:
    base = plan_offline(req.prompt)
    out: dict[str, Any] = {**base, "source": "offline rules (template planner)", "model_note": None}
    if base["workflow"]:
        out["errors"] = validate(base["workflow"], TOOLS, EVENTS)
    if req.use_llm:
        try:
            wf, reply = plan_model(req.prompt, _visitor(request))
        except llm.LimitReached:
            out["model_note"] = "the shared model is busy or at its limit; showing the offline plan"
            return out
        if reply is None:
            out["model_note"] = "no model answered; showing the offline plan"
        else:
            errs = validate(wf, TOOLS, EVENTS) if wf else ["model did not return a JSON workflow"]
            label = llm.source_label(reply)
            if errs:
                out["model_note"] = f"{label} proposed a plan and the validator rejected it: " + "; ".join(errs[:3])
                out["model_rejected"] = wf
            else:
                out.update(workflow=wf, abstain=False, errors=[], source=label,
                           model_note=f"{label} proposed this plan; it passed validation")
    return out


@app.post("/api/run")
async def run_ep(req: RunReq) -> dict[str, Any]:
    wf = _checked(req.workflow)
    if req.event not in SAMPLE_EVENTS:
        raise HTTPException(404, "unknown event")
    body = json.dumps(SAMPLE_EVENTS[req.event])
    now = int(time.time())
    header = signing.sign(DEMO_SECRET, now, body)
    sent = body
    if req.signature == "tampered":
        sent = body.replace("O-1001", "O-9001").replace("O-1003", "O-9001")
    elif req.signature == "stale":
        header = signing.sign(DEMO_SECRET, now - 3600, body)
    ok, why = signing.verify(DEMO_SECRET, header, sent, now)
    verify = {"accepted": ok, "reason": why, "mode": req.signature, "header": header[:40] + "..."}
    if not ok:
        return {"verify": verify, "run": None}
    result = await run(wf, json.loads(sent), dry_run=not req.approve_writes, backend=Backend())
    return {"verify": verify, "run": result}


@app.post("/api/access")
async def access(req: WfReq) -> dict[str, Any]:
    wf = _checked(req.workflow)
    checks = await asyncio.to_thread(access_test, wf, SAMPLE_EVENTS[req.event])
    return {"checks": checks, "launch_ready": all(c["ok"] for c in checks)}


@app.post("/api/kit")
async def kit(req: WfReq) -> dict[str, Any]:
    wf = _checked(req.workflow)
    checks = await asyncio.to_thread(access_test, wf, SAMPLE_EVENTS[req.event])
    return build_kit(wf, checks, req.gaps)


@app.get("/api/eval")
async def eval_ep() -> dict[str, Any]:
    return await asyncio.to_thread(run_all)


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
