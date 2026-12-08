from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import llm
from .data import CUSTOMERS, customer_summary, get_customer
from .diagnose import diagnose, narrate
from .evaluate import run as run_eval
from .integrate import build_artifact, validate
from .plan import build_plan

app = FastAPI(title="datacenter-integration-copilot", version="0.1.0")
STATIC = Path(__file__).parent / "static"


def _visitor(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (req.client.host if req.client else "")


def _customer(cid: str) -> dict[str, Any]:
    try:
        return get_customer(cid)
    except KeyError:
        raise HTTPException(404, f"unknown customer {cid}") from None


class CustomerReq(BaseModel):
    customer: str
    use_llm: bool = False


class DiagnoseReq(BaseModel):
    customer: str = "northfield"
    device: str | None = None
    log: str | None = Field(default=None, max_length=8000)
    use_llm: bool = False


@app.get("/health")
def health() -> dict[str, Any]:
    return {"ok": True, "llm_gateway": llm.enabled()}


@app.get("/api/customers")
def customers() -> list[dict[str, Any]]:
    return [customer_summary(c) for c in CUSTOMERS.values()]


@app.get("/api/customers/{cid}")
def customer(cid: str) -> dict[str, Any]:
    c = _customer(cid)
    c["samples"] = c["samples"][:12]
    return c


def _summary(plan: dict[str, Any], c: dict[str, Any], visitor: str) -> dict[str, str]:
    high = [r for r in plan["risks"] if r["severity"] == "high"]
    base = (
        f"{c['name']}: {len(plan['tasks'])} tasks, {len(plan['risks'])} risks "
        f"({len(high)} high). First: {plan['tasks'][0]['title']}."
    )
    if not llm.enabled():
        return {"text": base, "source": llm.source_label(None)}
    reply = llm.chat(
        "You brief a forward-deployed engineer in two sentences. Use only the facts given.",
        f"Site: {c['site']}\nTasks: {len(plan['tasks'])}\nRisks: {len(plan['risks'])}\n"
        + "\n".join(f"- {r['severity']}: {r['text']}" for r in plan["risks"]),
        visitor,
        200,
    )
    if reply and re.search(rf"\b{len(plan['risks'])}\b", reply.text):
        return {"text": reply.text, "source": llm.source_label(reply)}
    return {"text": base, "source": llm.source_label(reply, used_fallback=reply is not None)}


@app.post("/api/analyze")
def analyze(req: CustomerReq, request: Request) -> dict[str, Any]:
    c = _customer(req.customer)
    plan = build_plan(c)
    summary = (
        _summary(plan, c, _visitor(request))
        if req.use_llm
        else {"text": "", "source": llm.source_label(None)}
    )
    return {**plan, "summary": summary}


@app.post("/api/generate")
def generate(req: CustomerReq, request: Request) -> dict[str, Any]:
    c = _customer(req.customer)
    try:
        art = build_artifact(c, use_llm=req.use_llm and llm.enabled(), visitor=_visitor(request))
    except llm.LimitReached:
        return JSONResponse(
            {
                "detail": "Free model limit reached for this visitor; use the offline path or come back later."
            },
            status_code=429,
        )
    result = validate(c, art)
    return {
        "artifact": art if result["ready"] else None,
        "draft": art,
        "validation": result,
        "status": "ready" if result["ready"] else "blocked",
    }


@app.post("/api/diagnose")
def diagnose_ep(req: DiagnoseReq, request: Request) -> dict[str, Any]:
    c = _customer(req.customer)
    if req.log is None:
        if req.device not in c["logs"]:
            raise HTTPException(404, "unknown device")
        log = "\n".join(c["logs"][req.device])
    else:
        log = req.log
    res = diagnose(log)
    try:
        note = (
            narrate(res, _visitor(request))
            if req.use_llm
            else {"text": f"{res['meaning']} {res['fix']}", "source": llm.source_label(None)}
        )
    except llm.LimitReached:
        note = {
            "text": f"{res['meaning']} {res['fix']}",
            "source": "offline rules (free model limit reached)",
        }
    return {"log": log, **res, "note": note}


@app.get("/api/eval")
def eval_ep() -> dict[str, Any]:
    return run_eval()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
