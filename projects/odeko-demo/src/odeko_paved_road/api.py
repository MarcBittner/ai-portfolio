"""Paved-road console API. Stateless: the browser holds the generated repo; every endpoint is a
pure function of its input. Synthetic data, simulated runs, no AWS."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import yaml
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from odeko_paved_road import __version__, generate, parser, pipeline, restore, rush
from odeko_paved_road.presets import DEFAULT_PROMPT, PRESETS

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="odeko-demo", version=__version__)


class GenerateReq(BaseModel):
    description: str = Field(DEFAULT_PROMPT, max_length=1000)
    hpa_max: int = Field(3, ge=2, le=20)
    use_model: bool = False


class RushReq(BaseModel):
    files: dict[str, str] = Field(max_length=40)


class DiffReq(RushReq):
    path: str | None = None


class PipelineReq(BaseModel):
    description: str = Field(DEFAULT_PROMPT, max_length=1000)
    hpa_max: int = Field(3, ge=2, le=20)
    burn: float | None = None


class DrillReq(BaseModel):
    snapshot: Literal["seeded", "oversized"] = "seeded"


def _check(files: dict[str, str]) -> None:
    if sum(len(v) for v in files.values()) > 200_000:
        raise HTTPException(413, "repo too large")


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__}


@app.get("/api/presets")
def presets() -> dict:
    return {"default_prompt": DEFAULT_PROMPT,
            "presets": [{"id": k, "label": v["label"], "description": v["description"]}
                        for k, v in PRESETS.items()]}


@app.post("/api/generate")
def generate_repo(req: GenerateReq) -> dict:
    spec, routing = parser.parse(req.description, use_model=req.use_model)
    spec["hpa_max"] = req.hpa_max
    files = generate.generate(spec)
    return {"spec": spec, "routing": routing, "files": files, "file_paths": list(files),
            "writer": "template engine (tested code)"}


@app.post("/api/pr-diff")
def pr_diff(req: DiffReq) -> dict:
    _check(req.files)
    if req.path and req.path not in req.files:
        raise HTTPException(404, "no such file")
    return {"diff": generate.pr_diff(req.files, req.path)}


@app.post("/api/rush")
def run_rush(req: RushReq) -> dict:
    _check(req.files)
    try:
        return rush.replay(req.files)
    except (KeyError, TypeError, ValueError, yaml.YAMLError) as exc:
        raise HTTPException(422, f"cannot read hpa.yaml or slo.yaml: {exc}") from exc


@app.post("/api/pipeline")
def run_pipeline(req: PipelineReq) -> dict:
    spec, _ = parser.parse(req.description)
    spec["hpa_max"] = req.hpa_max
    return pipeline.view(spec, req.burn)


@app.post("/api/restore-drill")
def restore_drill(req: DrillReq) -> dict:
    return restore.drill(req.snapshot)


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-cache"})
