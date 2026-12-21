from __future__ import annotations

from dataclasses import fields
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import codec
from .calls import CLASSES, FRAME_MS, build, corpus
from .turn_taking import GATE, PRESETS, Config, evaluate, gate, run_call

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="full-duplex-turn-taking-lab", docs_url=None, redoc_url=None)


class CfgIn(BaseModel):
    preset: str | None = None
    vad_threshold: float | None = Field(None, ge=0.1, le=0.95)
    endpoint_ms: int | None = Field(None, ge=60, le=2000)
    semantic: bool | None = None
    incomplete_extra_ms: int | None = Field(None, ge=0, le=2000)
    barge_ms: int | None = Field(None, ge=40, le=1500)
    model_ms: int | None = Field(None, ge=0, le=1000)
    chunk_ms: int | None = Field(None, ge=20, le=400)


def to_config(c: CfgIn) -> Config:
    if c.preset and c.preset not in PRESETS:
        raise HTTPException(422, "unknown preset")
    base = PRESETS.get(c.preset or "baseline")
    over = {f.name: getattr(c, f.name) for f in fields(Config) if getattr(c, f.name, None) is not None}
    return Config(**{**base.to_dict(), **over})


@lru_cache(maxsize=1)
def _corpus():
    return corpus()


class RunIn(CfgIn):
    klass: str
    seed: int = Field(0, ge=0, le=999)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/meta")
def meta():
    return {"classes": CLASSES, "presets": {k: v.to_dict() for k, v in PRESETS.items()}, "gate": GATE, "frame_ms": FRAME_MS}


@app.post("/api/run")
def run(body: RunIn):
    if body.klass not in CLASSES:
        raise HTTPException(422, "unknown call class")
    call = build(body.klass, body.seed)
    res = run_call(call, to_config(body))
    return {
        "call": {"id": call.id, "klass": call.klass, "segments": call.segments, "duration_ms": len(call.frames) * FRAME_MS,
                 "true_end_ms": call.true_end_ms, "agent_window": call.agent_window, "user_onset_ms": call.user_onset_ms},
        "result": res,
        "vad": [round(v, 2) for v, _ in call.frames][::2],
    }


@app.post("/api/eval")
def eval_(body: CfgIn):
    ev = evaluate(_corpus(), to_config(body))
    return {**ev, "gate": gate(ev), "calls": len(_corpus())}


@app.get("/api/codec")
def codec_(stages: int = 4, chunk_ms: int = 80):
    return codec.encode(stages, max(20, min(400, chunk_ms)))


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
