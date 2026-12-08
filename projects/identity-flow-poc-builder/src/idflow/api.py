"""FastAPI service: analyze a customer, generate and validate the flow, replay a token exchange."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from idflow import __version__, agent, corpus, evaluate, llm
from idflow.flow import parse_requirements

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="identity-flow-poc-builder", version=__version__)


class Req(BaseModel):
    customer: str
    use_model: bool = False
    code: str | None = None


class Exch(BaseModel):
    customer: str
    user: str
    requested: list[str]
    stepup: bool = False


def _get(cid: str):
    if cid not in corpus.SPECS:
        raise HTTPException(404, f"unknown customer {cid}")
    return corpus.sample(cid)


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "gateway": llm.enabled()}


@app.get("/customers")
def customers() -> dict:
    out = []
    for cid in corpus.sample_ids():
        c = corpus.sample(cid)
        cfg = c.config
        out.append({"id": cid, "title": c.title, "summary": c.summary, "notes": c.notes,
                    "users": [u["id"] for u in cfg["users"]],
                    "tools": cfg["agent"]["tools"], "grants": cfg["agent"]["grants"],
                    "max_ttl_s": parse_requirements(c.notes)["agent_ttl_min"] * 60})
    return {"customers": out, "gateway": llm.enabled()}


@app.post("/analyze")
def analyze(req: Req, request: Request) -> dict:
    return agent.analyze(_get(req.customer), req.use_model, _visitor(request))


@app.post("/generate")
def generate(req: Req, request: Request) -> dict:
    return agent.generate(_get(req.customer), req.use_model, _visitor(request))


@app.post("/fix")
def fix(req: Req, request: Request) -> dict:
    if not req.code:
        raise HTTPException(422, "code is required")
    return agent.fix_and_rerun(_get(req.customer), req.code, req.use_model, _visitor(request))


@app.post("/exchange")
def exchange(req: Exch) -> dict:
    c = _get(req.customer)
    if req.user not in c.config["agent"]["grants"]:
        raise HTTPException(404, f"unknown user {req.user}")
    return agent.token_playground(c, req.user, req.requested, req.stepup)


@app.get("/eval")
def run_eval() -> dict:
    return evaluate.run()


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
