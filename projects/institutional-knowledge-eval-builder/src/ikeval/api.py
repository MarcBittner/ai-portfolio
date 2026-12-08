from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import llm
from .assist import answer_with_model, propose
from .build import build, facts
from .data import CUSTOMERS, summary
from .evaluate import run as run_eval
from .report import markdown
from .score import everything, iterate
from .text import sentences
from .workflows import WORKFLOWS

app = FastAPI(title="institutional-knowledge-eval-builder", version="0.1.0")
STATIC = Path(__file__).parent / "static"
MODEL_ITEMS = 3


def _visitor(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (req.client.host if req.client else "")


def _cust(cid: str) -> dict[str, Any]:
    if cid not in CUSTOMERS:
        raise HTTPException(404, f"unknown customer {cid}")
    return CUSTOMERS[cid]


class CustomerReq(BaseModel):
    customer: str


class ProposeReq(BaseModel):
    customer: str
    section: str


class CustomReq(BaseModel):
    text: str = Field(min_length=20, max_length=6000)


@app.get("/health")
def health() -> dict[str, Any]:
    return {"ok": True, "llm_gateway": llm.enabled()}


@app.get("/api/customers")
def customers() -> list[dict[str, Any]]:
    return [summary(c) for c in CUSTOMERS.values()]


@app.get("/api/customers/{cid}")
def customer(cid: str) -> dict[str, Any]:
    c = _cust(cid)
    return {**summary(c), "docs": c["docs"], "workflows": WORKFLOWS}


@app.post("/api/build")
def build_ep(req: CustomerReq) -> dict[str, Any]:
    return build(_cust(req.customer))


@app.post("/api/iterate")
def iterate_ep(req: CustomerReq) -> dict[str, Any]:
    c = _cust(req.customer)
    out = iterate(req.customer)
    out["report"] = markdown(c, out["built"], out["scores"], out["diagnosis"]["v2"], out["risks"])
    out["report_v3"] = markdown(c, out["built"], out["scores"], out["diagnosis"]["v3"], out["risks"])
    return out


@app.get("/api/platform")
def platform() -> list[dict[str, Any]]:
    return everything()["platform_feedback"]


@app.post("/api/model-run")
def model_run(req: CustomerReq, request: Request) -> dict[str, Any]:
    c = _cust(req.customer)
    it = iterate(req.customer)
    failed = {r["id"] for r in it["rows"]["v2"] if not r["pass"]}
    items = [i for i in it["built"]["items"] if i["id"] in failed][:MODEL_ITEMS]
    results = []
    try:
        results = [answer_with_model(c, i, _visitor(request)) for i in items]
        limited = False
    except llm.LimitReached:
        limited = True
    return {"results": results, "limited": limited, "gateway": llm.enabled(),
            "note": "Items that workflow v2 got wrong, answered by a model from retrieved excerpts, then validated by code."}


@app.post("/api/propose")
def propose_ep(req: ProposeReq, request: Request) -> dict[str, Any]:
    c = _cust(req.customer)
    existing = build(c)["items"]
    try:
        return propose(c, req.section, existing, _visitor(request))
    except KeyError:
        raise HTTPException(404, "unknown section") from None
    except llm.LimitReached:
        return {"accepted": None, "reasons": ["free model limit reached; try again later"], "source": "limit"}


@app.post("/api/custom")
def custom(req: CustomReq) -> dict[str, Any]:
    paras = [p.strip() for p in req.text.split("\n\n") if p.strip()]
    doc = {"id": "YD", "title": "Pasted document", "revision": "1", "effective": "", "status": "current",
           "sections": [{"id": f"YD.{i}", "heading": f"Paragraph {i}", "text": p} for i, p in enumerate(paras, 1)]}
    c = {"id": "yours", "docs": [doc], "sme": [], "unanswerable": [], "glossary": {}}
    b = build(c)
    total = sum(len(sentences(s["text"])) for s in doc["sections"])
    return {"built": b, "sentences": total, "with_figures": len({f["sentence"] for f in facts(c["docs"])}),
            "note": "Only sentences with a checkable figure or role become items; the rest are listed as not usable."}


@app.get("/api/eval")
def eval_ep() -> dict[str, Any]:
    return run_eval()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
