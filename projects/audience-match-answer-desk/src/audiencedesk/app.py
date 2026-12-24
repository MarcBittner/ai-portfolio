from __future__ import annotations

import hashlib
import json
import os
from functools import lru_cache
from pathlib import Path
from typing import Literal

import duckdb
from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import identity, llm, masking, retrieval

BUILD = Path(os.environ.get("BUILD_DIR", "build"))

app = FastAPI(title="Audience match and answer desk")


def query(load: int, sql: str) -> list[dict]:
    con = duckdb.connect(str(BUILD / f"load{load}.duckdb"), read_only=True)
    try:
        cur = con.execute(sql)
        names = [d[0] for d in cur.description]
        return [dict(zip(names, row, strict=True)) for row in cur.fetchall()]
    finally:
        con.close()


@lru_cache(maxsize=2)
def records(load: int) -> tuple:
    return tuple(query(load, "SELECT * FROM source_records ORDER BY source, source_id"))


class Customers(BaseModel):
    load: Literal[1, 2] = 1
    role: Literal["analyst", "steward"] = "analyst"
    decisions: dict[str, bool] = Field(default_factory=dict, max_length=50)


class Ask(BaseModel):
    question: str = Field(min_length=1, max_length=300)
    chunking: Literal["section", "window", "document"] = "section"
    method: Literal["hybrid", "keyword", "vector"] = "hybrid"
    audience: Literal["client", "agency"] = "client"
    write: bool = False


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/api/customers")
def customers(body: Customers) -> dict:
    found, asks = identity.resolve(list(records(body.load)), body.decisions)
    totals = {"records": len(records(body.load)), "customers": sum(bool(c["records"][0]["first_name"]) for c in found),
              "emailable": sum(c["email_ok"] for c in found),
              "unknown": sum(not c["records"][0]["first_name"] for c in found),
              "waiting": sum(a["decision"] is None for a in asks)}
    found, asks = masking.apply(body.role, found, asks)
    return {"totals": totals, "customers": found, "review": asks}


@app.get("/api/load/{load}")
def load_report(load: Literal["1", "2"]) -> dict:
    n = int(load)
    return {"checks": json.loads((BUILD / f"checks{n}.json").read_text()),
            "reconciliation": query(n, "SELECT * FROM load_reconciliation"),
            "rejected": query(n, "SELECT hit_id, visitor_id, strftime(hit_at, '%Y-%m-%d %H:%M') AS hit_at, page, "
                                 "reason FROM rejected_adobe_hits ORDER BY hit_id")}


@app.post("/api/ask")
def ask(body: Ask, request: Request) -> dict:
    hits = retrieval.index(body.chunking).search(body.question, body.method, body.audience)[:3]
    passages = [{k: h[k] for k in ("title", "heading", "text", "score")} for h in hits]
    if not retrieval.supported(hits, body.question):
        return {"found": False, "passages": passages, "answer": None, "note": ""}
    answer, note = None, ""
    if body.write:
        ip = request.headers.get("x-forwarded-for", "").split(",")[0] or (request.client and request.client.host) or ""
        out = llm.written_answer(body.question, [p["text"] for p in passages],
                                 hashlib.sha256(ip.encode()).hexdigest()[:16])
        answer, note = out["text"], out["why"]
    return {"found": True, "passages": passages, "answer": answer, "note": note}


@app.get("/api/score")
def score() -> dict:
    return {"rows": retrieval.scoreboard(), "chunkings": retrieval.CHUNKINGS, "methods": retrieval.METHODS}


dist = Path(os.environ.get("WEB_DIST", "web/dist"))
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True))
