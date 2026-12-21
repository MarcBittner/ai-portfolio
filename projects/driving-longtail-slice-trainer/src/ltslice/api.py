from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

from . import data, pipeline

app = FastAPI(title="driving-longtail-slice-trainer")
STATIC = Path(__file__).parent / "static"


def _recipe(name: str) -> str:
    if name not in pipeline.RECIPES:
        raise HTTPException(404, f"unknown recipe {name}")
    return name


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/recipes")
def recipes():
    return {"recipes": pipeline.RECIPES, "slices": list(data.SLICES), "tail": list(data.TAIL)}


@app.get("/api/compare/{recipe}")
def compare(recipe: str):
    return pipeline.compare(_recipe(recipe))


@app.get("/api/failures/{recipe}/{slice_name}")
def failures(recipe: str, slice_name: str):
    if slice_name not in data.SLICES:
        raise HTTPException(404, f"unknown slice {slice_name}")
    return {"failures": pipeline.failures(_recipe(recipe), slice_name)}


@app.get("/api/board/{recipe}")
def board(recipe: str):
    return pipeline.board(_recipe(recipe))
