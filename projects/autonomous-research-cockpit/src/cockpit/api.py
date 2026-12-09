from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import fleet, llm, sim

STATIC = Path(__file__).parent / "static"
SEED = 13
app = FastAPI(title="autonomous-research-cockpit", docs_url=None, redoc_url=None)


@lru_cache(maxsize=1)
def result() -> dict:
    return fleet.run(SEED)


def _visitor(request: Request) -> str:
    return request.headers.get("x-forwarded-for", request.client.host if request.client else "").split(",")[0].strip()


class ExperimentIn(BaseModel):
    blocks: list[str] = Field(min_length=1, max_length=len(sim.BLOCKS))
    alpha: float
    seeds: int = Field(ge=1, le=5)


class NoteIn(BaseModel):
    claim_id: str = Field(max_length=10)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "claims": result()["counts"]["claims"]}


@app.get("/api/problem")
def problem() -> dict:
    return {"blocks": [{"key": b, "text": sim.BLOCK_TEXT[b]} for b in sim.BLOCKS], "alphas": list(sim.ALPHAS),
            "baseline": sim.BASELINE.text(), "n_train": sim.N_TRAIN, "n_val": sim.N_VAL, "claim_margin": fleet.CLAIM_MARGIN,
            "review_seeds": fleet.REVIEW_SEEDS, "agents": list(fleet.AGENTS), "rounds": fleet.ROUNDS}


@app.get("/api/run")
def run() -> dict:
    res = result()
    rej, one = fleet.single_seed_rejected(res)
    slim = [{k: a[k] for k in ("agent", "round", "text", "claimed", "evidence_id")} | {"delta": a["evidence"]["delta"],
            "claim_id": a.get("claim_id"), "verdict": a.get("verdict")} for a in res["attempts"]]
    return {"counts": res["counts"], "attempts": slim, "claimed_board": _board(res["claimed_board"], "evidence"),
            "verified_board": _board(res["verified_board"], "review"), "single_seed_claims": one, "single_seed_rejected": rej}


def _board(rows: list[dict], key: str) -> list[dict]:
    return [{"claim_id": c["claim_id"], "agent": c["agent"], "text": c["text"], "gain": c[key]["delta"], "verdict": c["verdict"],
             "seeds": len(c[key]["seeds"])} for c in rows[:8]]


@app.get("/api/claim/{claim_id}")
def claim(claim_id: str) -> dict:
    for c in result()["claims"]:
        if c["claim_id"] == claim_id:
            return c
    raise HTTPException(404, "unknown claim")


@app.post("/api/note")
def note(body: NoteIn, request: Request) -> dict:
    c = claim(body.claim_id)
    r = llm.analyst_note(c, _visitor(request))
    return {"text": r.text, "tier": r.tier, "label": r.label, "model_written": r.ok}


@app.post("/api/experiment")
def experiment(body: ExperimentIn) -> dict:
    if body.alpha not in sim.ALPHAS or any(b not in sim.BLOCKS for b in body.blocks):
        raise HTTPException(422, "unknown block or alpha")
    return fleet.user_experiment(body.blocks, body.alpha, body.seeds, seed=hash_seed(body))


def hash_seed(body: ExperimentIn) -> int:
    return sum(ord(c) for c in ",".join(body.blocks)) * 31 + int(body.alpha * 100) + body.seeds


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
