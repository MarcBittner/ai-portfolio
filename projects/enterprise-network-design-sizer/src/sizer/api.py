from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import data, design, discover, llm
from . import evaluate as ev

STATIC = Path(__file__).parent / "static"
MAX_BODY = 20_000

app = FastAPI(title="enterprise-network-design-sizer", docs_url=None, redoc_url=None)


class DesignIn(BaseModel):
    renumber: dict[str, str] = Field(default_factory=dict, max_length=6)


@app.middleware("http")
async def _limit_body(request: Request, call_next):
    if int(request.headers.get("content-length") or 0) > MAX_BODY:
        return JSONResponse({"error": "request too large"}, status_code=413)
    return await call_next(request)


def _visitor(request: Request) -> str:
    return (request.headers.get("x-forwarded-for") or (request.client.host if request.client else "")).split(",")[0].strip()


def _customer(cid: str) -> dict:
    if cid not in data.CUSTOMERS:
        raise HTTPException(404, "unknown customer")
    return data.CUSTOMERS[cid]


def _design(cid: str, body: DesignIn) -> dict:
    _customer(cid)
    known = {f"{x['site']}/{x['segment']}" for x in data.CUSTOMERS[cid]["legacy"]}
    if set(body.renumber) - known:
        raise HTTPException(422, "renumber names a subnet that is not in the recorded environment")
    try:
        return design.build(cid, body.renumber or None)
    except ValueError as exc:
        raise HTTPException(422, f"invalid subnet: {exc}") from exc


@app.get("/health")
def health():
    return {"status": "ok", "llm_gateway": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/customers")
def customers():
    return {"guided": data.GUIDED, "customers": [{"id": c["id"], "name": c["name"], "vertical": c["vertical"]} for c in data.CUSTOMERS.values()]}


@app.get("/api/customer/{cid}")
def customer(cid: str):
    c = _customer(cid)
    return {**{k: v for k, v in c.items() if k != "notes"}, "notes": list(enumerate(c["notes"], 1)), "pains": discover.PAINS}


@app.get("/api/customer/{cid}/analyze")
def analyze(cid: str):
    c = _customer(cid)
    return {**discover.extract(c["notes"]), "code_pain": discover.top_pain(c["notes"])}


@app.get("/api/customer/{cid}/opinion")
def opinion(cid: str, request: Request):
    c = _customer(cid)
    return llm.opinion(c["notes"], discover.top_pain(c["notes"]), _visitor(request))


@app.post("/api/customer/{cid}/design")
def make_design(cid: str, body: DesignIn | None = None):
    return _design(cid, body or DesignIn())


@app.post("/api/customer/{cid}/brief")
def brief(cid: str, request: Request, body: DesignIn | None = None):
    d = _design(cid, body or DesignIn())
    out = llm.narrate(design.facts(d), design.template(d), _visitor(request))
    return {"text": out.text, "tier": out.tier, "label": out.label, "grounded": out.grounded, "facts": design.facts(d)}


@app.get("/api/eval")
def run_eval():
    return ev.run()


@app.get("/api/assumptions")
def assumptions():
    return design.ASSUMPTIONS
