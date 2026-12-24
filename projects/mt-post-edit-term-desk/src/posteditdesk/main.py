"""Serves the built page, a health check and one model call. No text a visitor enters is stored."""
import os
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, StringConstraints

from . import model

app = FastAPI(title="Post-edit term desk", docs_url=None, redoc_url=None)
cap = model.DayCap(int(os.environ.get("LLM_DAY_CAP", "300")))
Text = Annotated[str, StringConstraints(min_length=1, max_length=3000)]
Short = Annotated[str, StringConstraints(max_length=400)]


class EditRequest(BaseModel):
    locale: Literal["de-DE", "es-ES", "fr-FR", "it-IT", "ja-JP", "ko-KR"]
    source: Text
    target: Text
    faults: list[Short] = []
    terms: list[Short] = []


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/status")
def status():
    return {"model": model.configured()}


@app.post("/api/edit")
async def edit(req: EditRequest):
    if not model.configured():
        return JSONResponse({"reason": "no model is connected"}, 424)
    if not cap.take():
        return JSONResponse({"reason": "the model's calls for today are used up"}, 424)
    try:
        text, label = await model.edit(req.locale, req.source, req.target, req.faults[:20], req.terms[:20])
    except model.Unavailable:
        return JSONResponse({"reason": "the model did not answer"}, 424)
    return {"text": text, "label": label}


dist = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True), name="web")
