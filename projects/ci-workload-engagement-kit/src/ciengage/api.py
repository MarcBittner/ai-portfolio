from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import data, engine, evaluate, llm

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="ci-workload-engagement-kit", docs_url=None, redoc_url=None)
_EVAL: dict = {}
_PLANS: dict = {}


class CustIn(BaseModel):
    customer: str
    fixes: list[str] = Field(default_factory=list, max_length=8)


class AskIn(CustIn):
    text: str = Field(min_length=3, max_length=200)


class ExplainIn(CustIn):
    audience: str = "executive"


def _cust(body: CustIn) -> dict:
    if body.customer not in data.customers():
        raise HTTPException(404, "unknown customer")
    try:
        return data.get(body.customer, body.fixes)
    except (ValueError, StopIteration, KeyError) as exc:
        raise HTTPException(422, f"bad fix: {exc}") from exc


def _plan(body: CustIn) -> tuple[dict, dict]:
    c = _cust(body)
    key = (body.customer, tuple(body.fixes))
    if key not in _PLANS:
        if len(_PLANS) > 200:
            _PLANS.clear()
        _PLANS[key] = engine.full(c)
    return c, _PLANS[key]


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "customers": len(data.customers())}


@app.get("/api/customers")
def customers() -> list[dict]:
    return [{"id": c["id"], "name": c["name"], "stack": c["stack"], "source_ci": c["source_ci"], "situation": c["situation"],
             "pipelines": len(c["pipelines"]), "runs": len(c["runs"]), "agents": sum(q["agents"] for q in c["queues"].values())}
            for c in data.customers().values()]


@app.post("/api/plan")
def plan(body: CustIn) -> dict:
    return _plan(body)[1]


@app.post("/api/ask")
def ask(body: AskIn) -> dict:
    c, p = _plan(body)
    return engine.classify_text(body.text, c, p["findings"])


def facts(c: dict, out: dict) -> dict:
    d = out["decision"]["verdict"]
    f = {"customer": c["name"], "decision": d, "open": [x["cause"].replace("_", " ") for x in out["diagnosis"]],
         "routed": [a["text"] for a in out["asks"] if a["route"] == "route_out"], "product_gaps": sum(a["route"] == "product_gap" for a in out["asks"]),
         "change_requests": sum(a["route"] == "change_request" for a in out["asks"])}
    if out["estimate"]:
        e = out["estimate"]
        f.update({"hours": out["effort"]["hours"], "weeks": out["effort"]["weeks"], "p95_before": round(max(p["before_p95"] for p in e["pipelines"]) / 60),
                  "p95_after": round(max(p["after_p95"] for p in e["pipelines"]) / 60), "wait_after": round(max(p["after_wait"] for p in e["pipelines"])),
                  "cost_before": round(e["cost_before"]), "cost_after": round(e["cost_after"])})
    return f


@app.post("/api/explain")
def explain(body: ExplainIn, request: Request) -> dict:
    if body.audience not in llm.AUDIENCES:
        raise HTTPException(422, "unknown audience")
    c, out = _plan(body)
    visitor = request.headers.get("x-forwarded-for", request.client.host if request.client else "")
    e = llm.explain(facts(c, out), body.audience, visitor.split(",")[0].strip())
    return {"text": e.text, "tier": e.tier, "label": e.label, "grounded": e.grounded}


@app.get("/api/eval")
def eval_() -> dict:
    if not _EVAL:
        _EVAL.update(evaluate.run())
    return _EVAL


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
