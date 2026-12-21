from __future__ import annotations

import inspect
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import drift, llm, retrieval, teams
from .lessons import SPRINTS

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="sprint-lesson-lab", docs_url=None, redoc_url=None)

CELLS = {
    "chunk": {"title": "1. The passages we index", "fn": retrieval.tokens},
    "bm25": {"title": "2. Keyword ranking with BM25", "fn": retrieval.Bm25.search},
    "rerank": {"title": "3. Rerank the top candidates", "fn": retrieval.rerank},
    "eval": {"title": "4. Measure it: hit rate and MRR", "fn": retrieval.evaluate},
}


class NoteIn(BaseModel):
    kind: str = Field(pattern="^(sprint|team)$")
    id: str = Field(max_length=40)
    sid: str = Field(default="anon", max_length=64)


class RunIn(BaseModel):
    cell: str = Field(max_length=20)
    query: str = Field(default="how do I rank passages by keyword frequency", max_length=200)
    rerank: bool = True


@app.get("/health")
def health():
    return {"status": "ok", "llm_gateway": bool(os.environ.get("LLM_GATEWAY_URL")), "sprints": len(SPRINTS), "teams": len(teams.TEAMS)}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/catalog")
def catalog():
    return {
        "sprints": [{"id": k, "title": v["title"]} for k, v in SPRINTS.items()],
        "teams": [{"id": k, "title": v["title"]} for k, v in teams.TEAMS.items()],
        "cells": [{"id": k, "title": v["title"]} for k, v in CELLS.items()],
        "questions": [{"id": q, "query": text} for q, text, _ in retrieval.QUESTIONS],
    }


@app.get("/api/sprint/{sprint_id}")
def sprint(sprint_id: str):
    if sprint_id not in SPRINTS:
        raise HTTPException(404, "unknown sprint")
    return drift.adapt(sprint_id)


@app.get("/api/team/{team_id}")
def team(team_id: str):
    if team_id not in teams.TEAMS:
        raise HTTPException(404, "unknown team")
    return teams.review(team_id)


@app.post("/api/lecture/run")
def run_cell(body: RunIn):
    cell = CELLS.get(body.cell)
    if not cell:
        raise HTTPException(404, "unknown cell")
    code = inspect.getsource(cell["fn"])
    bm = retrieval.Bm25(retrieval.CORPUS)
    if body.cell == "chunk":
        out = {"passages": [{"id": i, "text": t} for i, t in retrieval.CORPUS.items()], "tokens_of_query": retrieval.tokens(body.query)}
    elif body.cell == "bm25":
        out = {"query": body.query, "top": [{"id": d, "score": round(s, 3), "text": retrieval.CORPUS[d]} for d, s in bm.search(body.query, 5)]}
    elif body.cell == "rerank":
        before = bm.search(body.query, 5)
        after = retrieval.rerank(body.query, before)
        out = {"query": body.query, "before": [{"id": d, "score": round(s, 3)} for d, s in before], "after": [{"id": d, "score": s} for d, s in after], "text": {d: retrieval.CORPUS[d] for d, _ in after}}
    else:
        out = {"bm25": retrieval.evaluate(False), "reranked": retrieval.evaluate(True)}
    return {"cell": body.cell, "title": cell["title"], "code": code, "output": out, "label": "Reranker here is a lexical stand-in for a cross-encoder; the pipeline around it is unchanged when you swap one in."}


@app.post("/api/note")
def note(body: NoteIn, request: Request):
    if body.kind == "sprint":
        if body.id not in SPRINTS:
            raise HTTPException(404, "unknown sprint")
        facts, template = drift.facts(drift.adapt(body.id))
    else:
        if body.id not in teams.TEAMS:
            raise HTTPException(404, "unknown team")
        facts, template = teams.facts(teams.review(body.id))
    visitor = request.headers.get("x-forwarded-for", request.client.host if request.client else "") or body.sid
    n = llm.narrate(facts, template, visitor.split(",")[0].strip())
    return {"text": n.text, "tier": n.tier, "label": n.label, "grounded": n.grounded, "facts": facts}
