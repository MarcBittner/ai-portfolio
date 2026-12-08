from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import llm
from .data import CUSTOMERS, customer_summary, get_customer
from .diagnose import diagnose, narrate
from .evaluate import run as run_eval
from .integrate import build_artifact, validate
from .plan import build_plan

app = FastAPI(title="compliance-integration-poc-assistant", version="0.1.0")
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
    customer: str = "harborview"
    connector: str | None = None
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
    c.pop("samples")
    return c


def _summary(plan: dict[str, Any], c: dict[str, Any], visitor: str) -> dict[str, str]:
    high = [r for r in plan["risks"] if r["severity"] == "high"]
    pcts = [f"{x['name']} {x['pct']}%" for x in plan["coverage"]]
    base = (
        f"{c['name']}: {len(plan['tasks'])} steps, {len(plan['risks'])} risks ({len(high)} high); "
        f"automatable coverage {', '.join(pcts)}."
    )
    if not llm.enabled():
        return {"text": base, "source": llm.source_label(None)}
    allowed = {str(len(plan["tasks"])), str(len(plan["risks"])), str(len(high))}
    allowed |= {str(x["pct"]) for x in plan["coverage"]}
    allowed |= {str(x["total"]) for x in plan["coverage"]} | {str(x["automated"]) for x in plan["coverage"]}
    reply = llm.chat(
        "You brief an account executive in two sentences. Use only the facts and numbers given.",
        f"Prospect: {c['profile']}\nSteps: {len(plan['tasks'])}\nRisks: {len(plan['risks'])} ({len(high)} high)\n"
        + "\n".join(f"Coverage {x['name']}: {x['pct']}%" for x in plan["coverage"])
        + "\n"
        + "\n".join(f"- {r['severity']}: {r['text']}" for r in plan["risks"][:4]),
        visitor,
        160,
    )
    if reply:
        nums = set(re.findall(r"\d+", reply.text))
        if nums <= allowed and any(str(x["pct"]) in nums for x in plan["coverage"]):
            return {"text": reply.text, "source": llm.source_label(reply)}
    return {"text": base, "source": llm.source_label(reply, used_fallback=reply is not None)}


@app.post("/api/analyze")
def analyze(req: CustomerReq, request: Request) -> dict[str, Any]:
    c = _customer(req.customer)
    plan = build_plan(c)
    try:
        summary = (
            _summary(plan, c, _visitor(request))
            if req.use_llm
            else {"text": "", "source": llm.source_label(None)}
        )
    except llm.LimitReached as e:
        summary = {"text": "", "source": e.label}
    return {**plan, "summary": summary}


@app.post("/api/generate")
def generate(req: CustomerReq, request: Request) -> dict[str, Any]:
    c = _customer(req.customer)
    art = build_artifact(c, use_llm=req.use_llm and llm.enabled(), visitor=_visitor(request))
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
        if req.connector not in c["logs"]:
            raise HTTPException(404, "no recorded log for that connector")
        log = "\n".join(c["logs"][req.connector])
    else:
        log = req.log
    res = diagnose(log)
    try:
        note = (
            narrate(res, _visitor(request))
            if req.use_llm
            else {"text": f"{res['meaning']} {res['fix']}", "source": llm.source_label(None)}
        )
    except llm.LimitReached as e:
        note = {"text": f"{res['meaning']} {res['fix']}", "source": e.label}
    return {"log": log, **res, "note": note}


@app.get("/api/eval")
def eval_ep() -> dict[str, Any]:
    return run_eval()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
