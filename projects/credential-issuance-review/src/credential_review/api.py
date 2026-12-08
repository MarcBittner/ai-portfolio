from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import data, explain, flow, llm, plan, standards
from .evaluate import run as run_eval

app = FastAPI(title="credential-issuance-review", version="0.1.0")
STATIC = Path(__file__).parent / "static"
_eval_cache: dict[str, Any] = {}
KNOBS = set(data.BASE_MAPPING)


def _visitor(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (req.client.host if req.client else "")


class Cust(BaseModel):
    customer: str = Field(max_length=40)
    patches: dict[str, Any] = Field(default_factory=dict, max_length=12)
    use_llm: bool = False


class Paste(BaseModel):
    text: str = Field(max_length=30_000)


def _check(req: Cust) -> None:
    if req.customer not in data.CUSTOMERS:
        raise HTTPException(404, "unknown customer")
    if set(req.patches) - KNOBS:
        raise HTTPException(400, "unknown setting in patches")


def _public(c: dict[str, Any]) -> dict[str, Any]:
    return {k: c[k] for k in ("id", "name", "blurb", "format", "requirements", "environment", "logs",
                              "records", "mapping")}


@app.get("/health")
def health() -> dict[str, Any]:
    return {"ok": True, "llm_gateway": llm.enabled()}


@app.get("/api/customers")
def customers() -> dict[str, Any]:
    return {"customers": [_public(c) for c in data.CUSTOMERS.values()], "as_of": data.AS_OF.isoformat()}


@app.post("/api/analyze")
def analyze(req: Cust, request: Request) -> dict[str, Any]:
    _check(req)
    p = plan.build_plan(data.customer(req.customer, req.patches))
    return {**p, "brief": explain.explain_plan(p, req.use_llm, _visitor(request))}


@app.post("/api/generate")
def generate(req: Cust) -> dict[str, Any]:
    _check(req)
    r = flow.run(req.customer, req.patches)
    return {"bundle": r["bundle"], "ready": r["ready"], "violations": r["violations"],
            "records_skipped": r["records_skipped"], "deferred": r["deferred"],
            "credentials_checked": r["credentials_checked"], "mapping": r["customer"]["mapping"]}


@app.post("/api/diagnose")
def diagnose_ep(req: Cust, request: Request) -> dict[str, Any]:
    _check(req)
    r = flow.run(req.customer, req.patches)
    return {"ready": r["ready"], "causes": r["causes"], "deferred": r["deferred"],
            "explanation": explain.explain_diagnosis(r["causes"], req.use_llm, _visitor(request))}


@app.post("/api/fixall")
def fixall(req: Cust) -> dict[str, Any]:
    _check(req)
    return flow.converge(req.customer, req.patches)


@app.post("/api/validate")
def validate(req: Paste) -> dict[str, Any]:
    try:
        doc = json.loads(req.text)
    except ValueError:
        raise HTTPException(400, "not valid JSON") from None
    if not isinstance(doc, dict):
        raise HTTPException(400, "expected one JSON object")
    viol = standards.check_credential(doc)
    return {"violations": viol, "ready": not viol, "kind": "mdoc" if "docType" in doc else "vc"}


@app.get("/api/rules")
def rules() -> dict[str, Any]:
    return {"rules": standards.rules_list()}


@app.get("/api/eval")
def eval_ep() -> dict[str, Any]:
    if "r" not in _eval_cache:
        _eval_cache["r"] = run_eval()
    return _eval_cache["r"]


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
