from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import llm
from .data import CUSTOMERS, customer_summary, get_customer
from .evaluate import run as run_eval
from .plan import build_plan, generate

app = FastAPI(title="agent-deployment-architecture-review", version="0.1.0")
STATIC = Path(__file__).parent / "static"


def _visitor(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (req.client.host if req.client else "")


def _customer(cid: str) -> dict[str, Any]:
    try:
        return get_customer(cid)
    except KeyError:
        raise HTTPException(404, f"unknown customer {cid}") from None


class Req(BaseModel):
    customer: str
    use_llm: bool = False


def deterministic_summary(c: dict[str, Any], plan: dict[str, Any]) -> str:
    high = [t for t in plan["tasks"] if t["severity"] == "high"]
    first = high[0]["title"] if high else plan["tasks"][0]["title"]
    return (
        f"{c['name']}: readiness {plan['score']}/100, {len(plan['tasks'])} findings "
        f"({len(high)} high), about {plan['total_days']:g} engineer-days. Start with: {first}."
    )


def summary(c: dict[str, Any], plan: dict[str, Any], visitor: str) -> dict[str, str]:
    base = deterministic_summary(c, plan)
    reply = llm.chat(
        "You brief a customer's engineering director. Answer in one plain sentence. Use only the facts given.",
        f"Start with 'Readiness {plan['score']}/100.' Then name the top fix.\n"
        + "\n".join(f"- {t['title']}" for t in plan["tasks"][:3]),
        visitor, 60,
    )
    if reply and re.search(rf"\b{plan['score']}\b", reply.text):
        return {"text": reply.text, "source": llm.source_label(reply)}
    return {"text": base, "source": llm.source_label(reply, used_fallback=reply is not None)}


@app.get("/health")
def health() -> dict[str, Any]:
    return {"ok": True, "llm_gateway": llm.enabled()}


@app.get("/api/customers")
def customers() -> list[dict[str, Any]]:
    return [customer_summary(c) for c in CUSTOMERS.values()]


@app.get("/api/customers/{cid}")
def customer(cid: str) -> dict[str, Any]:
    c = _customer(cid)
    bad = [t for t in c["traces"] if t["outcome"] != "ok" or any(s["status"] == "error" for s in t["spans"])]
    return {**{k: c[k] for k in ("id", "name", "summary", "notes", "infra", "agent")},
            "trace_count": len(c["traces"]), "problem_traces": bad[:6]}


@app.post("/api/analyze")
def analyze(req: Req, request: Request) -> dict[str, Any]:
    c = _customer(req.customer)
    plan = build_plan(c)
    if req.use_llm and llm.enabled():
        try:
            summ = summary(c, plan, _visitor(request))
        except llm.LimitReached:
            summ = {"text": deterministic_summary(c, plan), "source": "offline rules (free model limit reached)"}
    else:
        summ = {"text": deterministic_summary(c, plan), "source": llm.source_label(None)}
    return {**plan, "summary": summ}


@app.post("/api/generate")
def generate_ep(req: Req) -> dict[str, Any]:
    return generate(_customer(req.customer))


@app.get("/api/values/{cid}")
def values(cid: str) -> dict[str, Any]:
    import yaml

    return {"yaml": yaml.safe_dump(_customer(cid)["values"], sort_keys=False)}


@app.get("/api/eval")
def eval_ep() -> dict[str, Any]:
    return run_eval()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
