from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import assist, llm, prototype
from .data import CLASSES, CUSTOMERS, ROUTES, get_customer, samples
from .evaluate import run as run_eval
from .score import rank, risks, tasks

app = FastAPI(title="ai-transformation-scoping-agent", version="0.1.0")
STATIC = Path(__file__).parent / "static"
_models: dict[tuple[str, bool], prototype.Router] = {}


def _visitor(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (req.client.host if req.client else "")


def _customer(cid: str) -> dict[str, Any]:
    try:
        return get_customer(cid)
    except KeyError:
        raise HTTPException(404, f"unknown customer {cid}") from None


def _model(cid: str, fixed: bool) -> prototype.Router:
    if (cid, fixed) not in _models:
        _models[(cid, fixed)] = prototype.train(cid, fixed)
    return _models[(cid, fixed)]


class CustomerReq(BaseModel):
    customer: str
    use_llm: bool = False
    apply_fix: bool = False


class ClassifyReq(BaseModel):
    customer: str
    text: str = Field(max_length=2000)
    fixed: bool = False


@app.get("/health")
def health() -> dict[str, Any]:
    return {"ok": True, "llm_gateway": llm.enabled()}


@app.get("/api/customers")
def customers() -> list[dict[str, Any]]:
    return list(CUSTOMERS.values())


@app.get("/api/customers/{cid}")
def customer(cid: str) -> dict[str, Any]:
    c = _customer(cid)
    seen: dict[str, dict[str, str]] = {}
    for r in samples(cid, "holdout"):
        seen.setdefault(r["label"] if r["source"] != "portal_v2" else "portal_v2", r)
    return {**c, "examples": list(seen.values())}


@app.post("/api/analyze")
def analyze(req: CustomerReq, request: Request) -> dict[str, Any]:
    c = _customer(req.customer)
    r = rank(req.customer)
    top = r["ranked"][0]
    big = next(x for x in r["ranked"] if x["id"] == r["most_hours_pick"])
    base = (f"{c['name']}: start with {top['name'].lower()} ({top['expected_hours']:g} expected hours a week). "
            f"The biggest time sink, {big['name'].lower()}, scores {big['expected_hours']:g} because of what it needs first.")
    facts = f"NAME: {top['name'].lower()}. HOURS: {top['expected_hours']:g}."
    must = ["start with", top["name"].lower(), f"{top['expected_hours']:g}"]
    summary = assist.brief(facts, _visitor(request), base, must) if req.use_llm else {"text": base, "source": llm.source_label(None)}
    return {**r, "risks": risks(req.customer), "tasks": tasks(req.customer), "summary": summary}


@app.post("/api/prototype")
def prototype_ep(req: CustomerReq, request: Request) -> dict[str, Any]:
    _customer(req.customer)
    cid = req.customer
    top = rank(cid)["ranked"][0]
    if not top["sampled"]:
        raise HTTPException(409, "top candidate has no labelled sample")
    before = None
    model = _model(cid, req.apply_fix)
    v = prototype.validate(cid, model)
    if req.apply_fix:
        b = prototype.validate(cid, _model(cid, False))
        before = {"metrics": b["metrics"], "sources": b["sources"], "ready": b["ready"]}
    abstained = v.pop("_abstained")
    out: dict[str, Any] = {"customer": cid, "process": top["name"], "fixed": req.apply_fix, "before_fix": before, "validation": v,
                           "status": "ready" if v["ready"] else "blocked", "artifact": None, "impact": None, "diagnosis": None}
    if v["ready"]:
        spec = prototype.spec(cid, model)
        imp = prototype.impact(cid, v["metrics"])
        out["artifact"] = {"spec": spec, "playbook": prototype.playbook(cid, v, imp, spec)}
        out["impact"] = imp
    else:
        out["diagnosis"] = prototype.diagnose(cid, model, v)
    if req.use_llm and llm.enabled():
        out["assist"] = assist.suggest(list(CLASSES[cid]), abstained, _visitor(request))
    return out


@app.post("/api/classify")
def classify(req: ClassifyReq) -> dict[str, Any]:
    _customer(req.customer)
    p = _model(req.customer, req.fixed).predict(req.text)
    auto = (not p["abstain"]) and CLASSES[req.customer][p["label"]]
    why = ("confident and an automated class" if auto else
           "too few known words, a person decides" if p["coverage"] < prototype.MIN_COVERAGE else
           "low margin over the runner-up, a person decides" if p["abstain"] else "human-only class, a person decides")
    return {**p, "decision": "auto" if auto else "person", "route": ROUTES[req.customer][p["label"]] if auto else "person's queue", "why": why}


@app.get("/api/eval")
def eval_ep() -> dict[str, Any]:
    return run_eval()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
