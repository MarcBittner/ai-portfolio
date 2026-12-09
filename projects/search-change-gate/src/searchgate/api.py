"""FastAPI service for the change review desk."""

from __future__ import annotations

import threading
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from searchgate import __version__, agent, evaluate, gate, llm
from searchgate.changes import CHANGES

STATIC = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(_: FastAPI):
    threading.Thread(target=evaluate.run, daemon=True).start()
    yield


app = FastAPI(title="search-change-gate", version=__version__, lifespan=lifespan)


class Req(BaseModel):
    patch: dict = Field(max_length=12)
    use_model: bool = False


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


def _checked(fn, *args):
    try:
        return fn(*args)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "gateway": llm.enabled()}


@app.get("/changes")
def changes() -> dict:
    return {"changes": CHANGES, "baseline": gate.BASE.to_dict(), "thresholds": gate.THRESHOLDS,
            "scale": gate.SCALE, "documents": len(gate.PRODUCTS), "queries": len(gate.QUERIES),
            "gateway": llm.enabled()}


@app.post("/review")
def review(req: Req) -> dict:
    r = _checked(gate.review, req.patch)
    for key in ("before", "after"):
        cfg = r[f"config_{key}"]
        r[f"solr_{key}"], r[f"vespa_{key}"] = gate.solr_params(cfg), gate.vespa_profile(cfg)
    return r


@app.post("/drill/{qid}")
def drill(qid: str, req: Req) -> dict:
    try:
        return _checked(gate.drill, qid, req.patch)
    except KeyError as e:
        raise HTTPException(404, f"unknown query {qid}") from e


@app.post("/ai-review")
def ai_review(req: Req, request: Request) -> dict:
    return _checked(agent.review, req.patch, req.use_model, _visitor(request))


@app.post("/ai-fix")
def ai_fix(req: Req, request: Request) -> dict:
    return _checked(agent.fix, req.patch, req.use_model, _visitor(request))


@app.get("/eval")
def eval_report() -> dict:
    return evaluate.run()


@app.get("/")
def home() -> FileResponse:
    return FileResponse(STATIC / "index.html")
