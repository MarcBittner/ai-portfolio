from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from avmine import __version__, evaluate
from avmine.corpus import FIELDS, QUERIES, build
from avmine.search import Index

STATIC = Path(__file__).parent / "static"
INDEX = Index(build())
INDEX_VERSION = hashlib.sha256("|".join(c.id + c.text for c in INDEX.clips).encode()).hexdigest()[:12]

app = FastAPI(title="av-event-mining-search", version=__version__)


class Search(BaseModel):
    q: str = Field(min_length=2, max_length=200)
    mode: str = "hybrid"
    k: int = Field(default=10, ge=1, le=50)
    weather: str | None = None


def _search(r: Search) -> list[dict]:
    if r.mode not in evaluate.MODES:
        raise HTTPException(422, f"mode must be one of {evaluate.MODES}")
    if r.weather and r.weather not in FIELDS["weather"]:
        raise HTTPException(422, "unknown weather filter")
    return [{"id": INDEX.clips[i].id, "score": round(s, 4), "text": INDEX.clips[i].text,
             "attrs": INDEX.clips[i].attrs} for i, s in INDEX.rank(r.q, r.mode, r.k, r.weather)]


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "clips": len(INDEX.clips), "index": INDEX_VERSION}


@app.get("/samples")
def samples() -> dict:
    return {"queries": [q for q, _ in QUERIES], "weather": list(FIELDS["weather"]),
            "clips": len(INDEX.clips)}


@app.post("/search")
def search(r: Search) -> dict:
    return {"query": r.q, "mode": r.mode, "results": _search(r)}


@app.post("/compare")
def compare(r: Search) -> dict:
    return {"query": r.q, "modes": {m: _search(r.model_copy(update={"mode": m})) for m in evaluate.MODES}}


@app.post("/curate")
def curate(r: Search) -> dict:
    hits = _search(r)
    ids = sorted(h["id"] for h in hits)
    lineage = {"query": r.q, "mode": r.mode, "weather_filter": r.weather, "k": r.k,
               "index_version": INDEX_VERSION, "clip_ids": ids}
    digest = hashlib.sha256(json.dumps(lineage, sort_keys=True).encode()).hexdigest()
    coverage = {f: dict(Counter(h["attrs"][f] for h in hits)) for f in FIELDS}
    return {"dataset_id": f"ds-{digest[:12]}", "sha256": digest, "lineage": lineage,
            "size": len(ids), "coverage": coverage}


@app.get("/eval")
def run_eval() -> dict:
    return evaluate.run()


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
