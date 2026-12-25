from __future__ import annotations

from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import cost, evals, llm, mcp, metrics, reason, signals
from .data import clients

app = FastAPI(title="Client books assistant")
PAGE = Path(__file__).parent / "static" / "index.html"
ClientId = Literal["harbor", "juniper", "copperline", "brightwater", "summit", "pinecrest"]
VersionId = Literal["v1", "v2", "v3"]


class Ask(BaseModel):
    question: str = Field(min_length=2, max_length=300)
    client: ClientId
    version: VersionId = "v2"
    live: bool = False


class Correction(BaseModel):
    question: str = Field(min_length=2, max_length=300)
    client: ClientId
    metrics: list[str] = Field(max_length=8)


class Compare(BaseModel):
    a: VersionId = "v1"
    b: VersionId = "v2"
    corrections: list[Correction] = Field(default_factory=list, max_length=20)


class ModelCase(BaseModel):
    index: int = Field(ge=0, lt=len(evals.CASES))


def visitor(request: Request) -> str:
    forwarded = request.headers.get("cf-connecting-ip") or request.headers.get("x-forwarded-for", "")
    return forwarded.split(",")[0].strip()[:64]


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "clients": len(clients()), "model_configured": llm.enabled()}


@app.get("/")
def page() -> FileResponse:
    return FileResponse(PAGE, headers={"Cache-Control": "no-cache"})


@app.get("/api/start")
def start() -> dict:
    return {"clients": clients(), "signals": signals.signals(), "definitions": metrics.DEFINITIONS,
            "versions": {k: v.note for k, v in reason.VERSIONS.items()}, "cases": len(evals.CASES)}


@app.post("/api/ask")
def ask(body: Ask, request: Request) -> dict:
    return reason.answer(body.question, body.client, body.version, body.live, visitor(request))


@app.post("/api/evals")
def run_evals(body: Compare) -> dict:
    known = dict(metrics.DEFINITIONS)
    extra = []
    for c in body.corrections:
        if any(m.partition("@")[0] not in known for m in c.metrics):
            raise HTTPException(422, "unknown metric in correction")
        extra.append(("banker corrections", c.client, c.question, " ".join(c.metrics)))
    return evals.compare(body.a, body.b, extra)


@app.post("/api/model-case")
def model_case(body: ModelCase, request: Request) -> dict:
    category, client, question, expected = evals.CASES[body.index]
    wanted, reply = reason.model_plan(question, visitor(request))
    want = sorted(expected.split())
    return {"category": category, "question": question, "expected": want, "answered": reply is not None,
            "got": wanted, "ok": wanted is not None and sorted(wanted) == want,
            "rules_ok": evals.run_case(evals.CASES[body.index], "v2")["ok"], "model": reply["model"] if reply else ""}


@app.get("/api/cost")
def costs(per_month: int = 10_000, cache: bool = True) -> dict:
    return cost.report(max(0, min(per_month, 10_000_000)), cache)


@app.post("/mcp")
def model_context_protocol(message: dict, response: Response):
    out = mcp.handle(message)
    if out is None:
        response.status_code = 202
        return {}
    return out
