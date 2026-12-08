from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import evaluate as ev
from . import llm
from .data import CUSTOMERS
from .engine import review
from .plan import MAX_BYTES, InventoryError

STATIC = Path(__file__).parent / "static"

app = FastAPI(title="infrastructure-identity-rollout-assistant", docs_url=None, redoc_url=None)


class ReviewIn(BaseModel):
    customer: str = "harbor-payments"
    inventory: str | None = Field(default=None, max_length=MAX_BYTES)


class ExplainIn(ReviewIn):
    kind: str = Field(pattern="^(plan|diagnosis)$")
    code: str = ""


@app.exception_handler(InventoryError)
async def _inventory_error(_: Request, exc: InventoryError):
    return JSONResponse({"error": str(exc)}, status_code=422)


@app.middleware("http")
async def _limit_body(request: Request, call_next):
    if int(request.headers.get("content-length") or 0) > MAX_BYTES + 2000:
        return JSONResponse({"error": "request too large"}, status_code=413)
    return await call_next(request)


@app.get("/health")
def health():
    return {"status": "ok", "llm_gateway": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


def _text(body: ReviewIn) -> tuple[str, str]:
    if body.inventory is not None:
        return body.inventory, "pasted inventory"
    if body.customer not in CUSTOMERS:
        raise HTTPException(404, "unknown customer")
    return CUSTOMERS[body.customer].text, body.customer


@app.get("/api/customers")
def customers():
    return {"customers": [{"id": c.id, "title": c.title, "blurb": c.blurb, "guided": c.guided} for c in CUSTOMERS.values()]}


@app.get("/api/inventory/{name}")
def inventory(name: str):
    if name not in CUSTOMERS:
        raise HTTPException(404, "unknown customer")
    return {"id": name, "inventory": CUSTOMERS[name].text}


@app.post("/api/review")
def do_review(body: ReviewIn):
    text, source = _text(body)
    return {"source": source, **review(text)}


@app.post("/api/explain")
def explain(body: ExplainIn, request: Request):
    text, _ = _text(body)
    res = review(text)
    if body.kind == "plan":
        facts, template = llm.plan_facts(res["plan"])
    else:
        dep = res["deployed"] or {}
        d = next((x for x in dep.get("diagnoses", []) if x["code"] == body.code), None)
        if d is None:
            raise HTTPException(404, "no such diagnosis")
        facts, template = llm.diagnosis_facts(res["customer"], d, len([r for r in dep["replay"] if not r["pass"]]),
                                              dep["samples_total"])
    visitor = request.headers.get("x-forwarded-for", request.client.host if request.client else "")
    out = llm.explain(facts, template, visitor.split(",")[0].strip())
    return {"text": out.text, "tier": out.tier, "label": out.label, "grounded": out.grounded}


@app.get("/api/eval")
def run_eval():
    return ev.run()
