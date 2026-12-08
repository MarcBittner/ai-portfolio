from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import chart, data, engine, evaluate, llm

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="helm-deployment-debug-agent", docs_url=None, redoc_url=None)
_EVAL: dict = {}


class CustIn(BaseModel):
    customer: str


class ExplainIn(CustIn):
    audience: str = "customer"


class ValidateIn(CustIn):
    values: str = Field(max_length=6000)


def _cust(cid: str) -> dict:
    if cid not in data.customers():
        raise HTTPException(404, "unknown customer")
    return data.get(cid)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "customers": len(data.customers())}


@app.get("/api/customers")
def customers() -> list[dict]:
    return [{"id": c["id"], "name": c["name"], "situation": c["situation"], "status": c["release"]["status"], "revision": c["release"]["revision"]}
            for c in data.customers().values()]


@app.post("/api/engagement")
def engagement(body: CustIn) -> dict:
    c = _cust(body.customer)
    out = engine.full(c)
    return {"id": c["id"], "name": c["name"], "release": c["release"], "notes": c["notes"], "values": chart.dump(c["values"]), "logs": c["logs"],
            "analysis": out["analysis"]}


@app.post("/api/diagnose")
def diagnose(body: CustIn) -> dict:
    c = _cust(body.customer)
    return {"findings": engine.diagnose(c), "checks": engine.validate(c, chart.dump(c["values"]))["checks"]}


@app.post("/api/generate")
def generate(body: CustIn) -> dict:
    return engine.generate(_cust(body.customer))


@app.post("/api/suggestion")
def suggestion(body: CustIn) -> dict:
    c = _cust(body.customer)
    return {"values": data.suggestion_text(c), "note": "the customer's own attempt at a fix" if c["suggestion"] else "nothing suggested"}


@app.post("/api/validate")
def validate(body: ValidateIn) -> dict:
    return engine.validate(_cust(body.customer), body.values)


@app.post("/api/explain")
def explain(body: ExplainIn, request: Request) -> dict:
    if body.audience not in llm.AUDIENCES:
        raise HTTPException(422, "unknown audience")
    c = _cust(body.customer)
    visitor = request.headers.get("x-forwarded-for", request.client.host if request.client else "")
    e = llm.explain(engine.facts(c, engine.full(c)), body.audience, visitor.split(",")[0].strip())
    return {"text": e.text, "tier": e.tier, "label": e.label, "grounded": e.grounded}


@app.get("/api/eval")
def eval_() -> dict:
    if not _EVAL:
        _EVAL.update(evaluate.run())
    return _EVAL


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
