from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import data, engine, evaluate, llm

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="zero-trust-access-explainer", docs_url=None, redoc_url=None)
_EVAL: dict = {}


class CustIn(BaseModel):
    customer: str
    fixes: list[str] = Field(default_factory=list, max_length=8)


class ExplainIn(CustIn):
    audience: str = "security"


def _cust(body: CustIn) -> dict:
    if body.customer not in data.customers():
        raise HTTPException(404, "unknown customer")
    try:
        return data.get(body.customer, body.fixes)
    except (ValueError, StopIteration) as exc:
        raise HTTPException(422, f"bad fix: {exc}") from exc


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "customers": len(data.customers())}


@app.get("/api/customers")
def customers() -> list[dict]:
    return [{"id": c["id"], "name": c["name"], "idp": c["idp"], "cloud": c["cloud"], "situation": c["situation"],
             "users": len(c["users"]), "resources": len(c["resources"])} for c in data.customers().values()]


@app.post("/api/inventory")
def inventory(body: CustIn) -> dict:
    c = _cust(body)
    return {"id": c["id"], "name": c["name"], "idp": c["idp"], "resources": c["resources"], "sites": c["sites"],
            "groups": {g: sum(1 for u in c["users"] if u["group"] == g) for g in sorted({u["group"] for u in c["users"]})},
            "probes": c["probes"], "sessions": sum(r["sessions"] for r in c["log"])}


@app.post("/api/plan")
def plan(body: CustIn) -> dict:
    return engine.full(_cust(body))


def facts(c: dict, out: dict) -> dict:
    imp = out["validation"]["impact"]
    return {"customer": c["name"], "users": imp["users"], "resources": imp["resources"], "reach_before": imp["before_pairs"],
            "reach_after": imp["after_pairs"], "reduction_pct": imp["reduction_pct"],
            "preserved_pct": round(out["validation"]["replay"]["preserved"] * 100),
            "unmet": [k["text"] for k in out["criteria"] if not k["met"]], "decision": out["decision"]["verdict"].replace("_", " ")}


@app.post("/api/explain")
def explain(body: ExplainIn, request: Request) -> dict:
    if body.audience not in llm.AUDIENCES:
        raise HTTPException(422, "unknown audience")
    c = _cust(body)
    out = engine.full(c)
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
