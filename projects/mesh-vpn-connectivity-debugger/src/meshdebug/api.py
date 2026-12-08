from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import llm
from .artifacts import build, case_log, validate_grant
from .data import ORDER, get, summary
from .diagnose import diagnose, parse_lines
from .evaluate import run as run_eval

app = FastAPI(title="mesh-vpn-connectivity-debugger", version="0.1.0")
STATIC = Path(__file__).parent / "static"


def _visitor(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (req.client.host if req.client else "")


def _case(cid: str) -> dict[str, Any]:
    try:
        return get(cid)
    except KeyError:
        raise HTTPException(404, f"unknown customer {cid}") from None


class CaseReq(BaseModel):
    customer: str
    followup: bool = False
    use_llm: bool = False


class GrantReq(BaseModel):
    customer: str = "alder"
    grant: dict[str, Any]


class PasteReq(BaseModel):
    log: str = Field(max_length=8000)
    netcheck: str = Field(default="", max_length=4000)
    use_llm: bool = False


def _explain(diag: dict[str, Any], use_llm: bool, visitor: str) -> dict[str, Any]:
    if use_llm and llm.enabled():
        return llm.narrate(diag, visitor)
    return {"text": f"{diag['meaning']} {diag['fix']}".strip(), "source": llm.source_label(None)}


@app.get("/health")
def health() -> dict[str, Any]:
    return {"ok": True, "llm_gateway": llm.enabled()}


@app.get("/api/customers")
def customers() -> list[dict[str, Any]]:
    return [summary(get(c)) for c in ORDER]


@app.get("/api/customers/{cid}")
def customer(cid: str) -> dict[str, Any]:
    c = _case(cid)
    return {k: c.get(k) for k in ("id", "name", "tagline", "ticket", "notes", "nodes", "netchecks")} | {
        "logs": parse_lines(case_log(c)), "has_followup": bool(c.get("followup")),
        "acl": c.get("acl"), "pprof": c.get("pprof")}


@app.post("/api/analyze")
def analyze(req: CaseReq, request: Request) -> dict[str, Any]:
    c = _case(req.customer)
    out = build(c, req.followup)
    diag = out["diagnosis"]
    return out | {"explain": _explain(diag, req.use_llm, _visitor(request)),
                  "status": None if out["validation"] is None else ("ready" if out["validation"]["ready"] else "blocked"),
                  "followup_note": c["followup"]["note"] if req.followup and c.get("followup") else None}


@app.post("/api/validate-grant")
def validate(req: GrantReq) -> dict[str, Any]:
    c = _case(req.customer)
    if not c.get("acl"):
        raise HTTPException(400, "this customer has no access policy")
    return validate_grant(c, req.grant)


@app.post("/api/diagnose")
def diagnose_pasted(req: PasteReq, request: Request) -> dict[str, Any]:
    diag = diagnose(req.log, {"pasted": req.netcheck} if req.netcheck.strip() else None)
    theory = None
    if diag["cause"] == "inconclusive" and req.use_llm and llm.enabled():
        theory = llm.propose_theory(parse_lines(req.log), _visitor(request))
    return diag | {"explain": _explain(diag, req.use_llm, _visitor(request)), "model_theory": theory}


@app.get("/api/eval")
def eval_ep() -> dict[str, Any]:
    return run_eval()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
