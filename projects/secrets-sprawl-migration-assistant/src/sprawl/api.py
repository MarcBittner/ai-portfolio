from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import llm
from .data import CUSTOMERS, customer_summary, get_customer
from .diagnose import diagnose, narrate
from .evaluate import run as run_eval
from .feedback import across_customers, extract_rules, grounded, propose_with_model
from .plan import build_plan
from .rollout import rollout
from .scan import scan_text
from .validate import validate

app = FastAPI(title="secrets-sprawl-migration-assistant", version="0.1.0")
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
    customer: str = "cinder"
    log: str | None = Field(default=None, max_length=8000)
    use_llm: bool = False


class ScanReq(BaseModel):
    text: str = Field(max_length=8000)
    name: str = ".env.production"


def _public_group(g: dict[str, Any]) -> dict[str, Any]:
    return {k: g[k] for k in ("path", "team", "key", "kind", "envs", "score", "level", "rotation", "reasons", "import",
                              "deploy_credential", "sources")}


@app.get("/health")
def health() -> dict[str, Any]:
    return {"ok": True, "llm_gateway": llm.enabled()}


@app.get("/api/customers")
def customers() -> list[dict[str, Any]]:
    return [customer_summary(c) for c in CUSTOMERS.values()]


@app.get("/api/customers/{cid}")
def customer(cid: str) -> dict[str, Any]:
    c = _customer(cid)
    return {k: c[k] for k in ("id", "name", "tagline", "notes")} | {
        "files": sorted(c["files"]), "history": [{k: h[k] for k in ("sha", "date", "path", "action")} for h in c["history"]]}


@app.post("/api/scan")
def scan(req: CustomerReq) -> dict[str, Any]:
    c = _customer(req.customer)
    plan = build_plan(c)
    levels = {lv: sum(g["level"] == lv for g in plan["groups"]) for lv in ("critical", "high", "medium", "low")}
    return {"secrets": [_public_group(g) for g in plan["groups"]], "levels": levels,
            "rotation_required": sum(g["rotation"] == "required" for g in plan["groups"])}


@app.post("/api/scan-text")
def scan_pasted(req: ScanReq) -> dict[str, Any]:
    found = scan_text(req.name, req.text)
    return {"findings": [f.public() for f in found], "note": "Nothing is stored; values are masked."}


@app.post("/api/plan")
def plan_ep(req: CustomerReq) -> dict[str, Any]:
    c = _customer(req.customer)
    plan = build_plan(c)
    res = validate(c, plan)
    art = {"manifest": plan["manifest"], "patches": plan["patches"], "rotation": plan["rotation"], "by_team": plan["by_team"]}
    return {"status": "ready" if res["ready"] else "blocked", "artifact": art if res["ready"] else None, "draft": art,
            "validation": res}


@app.post("/api/diagnose")
def diagnose_ep(req: DiagnoseReq, request: Request) -> dict[str, Any]:
    c = _customer(req.customer)
    log = req.log if req.log is not None else "\n".join(c["poc_log"])
    res = diagnose(log, c["notes"])
    try:
        note = narrate(res, _visitor(request)) if req.use_llm and llm.enabled() else {
            "text": f"{res['meaning']} {res['fix']}", "source": llm.source_label(None)}
    except llm.LimitReached:
        note = {"text": f"{res['meaning']} {res['fix']}", "source": "offline rules (free model limit reached)"}
    return {"log": log, **res, "explain": note}


@app.post("/api/rollout")
def rollout_ep(req: CustomerReq) -> dict[str, Any]:
    return rollout(_customer(req.customer))


@app.post("/api/friction")
def friction(req: CustomerReq, request: Request) -> dict[str, Any]:
    c = _customer(req.customer)
    items = extract_rules(c["notes"])
    model = {"source": llm.source_label(None), "added": 0}
    if req.use_llm and llm.enabled():
        try:
            extra, src = propose_with_model(c["notes"], items, _visitor(request))
        except llm.LimitReached:
            extra, src = [], "offline rules (free model limit reached)"
        extra = [i for i in extra if grounded(i, c["notes"])]
        items += extra
        model = {"source": src, "added": len(extra)}
    return {"items": items, "model": model}


@app.get("/api/feedback")
def feedback_ep() -> dict[str, Any]:
    return across_customers()


@app.get("/api/eval")
def eval_ep() -> dict[str, Any]:
    return run_eval()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
