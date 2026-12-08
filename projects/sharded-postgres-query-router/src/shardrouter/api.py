"""FastAPI service: route a statement, rehearse a reshard, show the eval. State is in memory."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from shardrouter import __version__, evaluate, llm
from shardrouter.cases import BAD_PROPOSALS, BY_ID, CASES
from shardrouter.data import SCHEMA_TEXT, cluster
from shardrouter.execute import check_proposal
from shardrouter.guard import Rejected
from shardrouter.reshard import rehearse
from shardrouter.router import route

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="sharded-postgres-query-router", version=__version__)
_eval: dict = {}


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "cases": len(CASES),
            "gateway": llm.configured()}


@app.get("/api/cases")
def cases() -> dict:
    return {"schema": SCHEMA_TEXT,
            "cases": [{"id": c.id, "title": c.title, "blurb": c.blurb, "sql": c.sql,
                       "expect": c.expect, "guided": c.guided} for c in CASES]}


class RouteReq(BaseModel):
    sql: str
    shards: int = 4
    use_model: bool = False


@app.post("/api/route")
def do_route(req: RouteReq, request: Request) -> dict:
    if req.shards not in (2, 4, 8):
        raise HTTPException(422, "shards must be 2, 4 or 8")
    if len(req.sql) > 2000:
        raise HTTPException(422, "statement too long")
    return route(req.sql, req.shards, req.use_model, _visitor(request))


@app.get("/api/bad-proposals")
def bad_proposals() -> list[dict]:
    return [{"id": b["id"], "label": b["label"]} for b in BAD_PROPOSALS]


class BadReq(BaseModel):
    id: str


@app.post("/api/bad-proposals")
def try_bad(req: BadReq) -> dict:
    b = next((x for x in BAD_PROPOSALS if x["id"] == req.id), None)
    if not b:
        raise HTTPException(404, "unknown proposal")
    base = {"label": b["label"], "scatter": b["scatter"], "merge": b["merge"],
            "query": BY_ID[b["case"]].sql}
    try:
        check_proposal(cluster(4), BY_ID[b["case"]].sql, b["scatter"], b["merge"])
    except Rejected as exc:
        return {**base, "accepted": False, "reason": str(exc)}
    return {**base, "accepted": True, "reason": ""}


class ReshardReq(BaseModel):
    lose_write: bool = False


@app.post("/api/reshard")
def reshard(req: ReshardReq) -> dict:
    return rehearse(2, 4, req.lose_write)


@app.get("/api/eval")
def get_eval() -> dict:
    if not _eval:
        _eval.update(evaluate.run())
    return _eval


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
