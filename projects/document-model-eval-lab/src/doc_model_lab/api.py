from __future__ import annotations

import random
from pathlib import Path

import numpy as np
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import experiment as ex
from .components import featurize
from .corpus import CLASSES, make_doc
from .evalkit import GATES

app = FastAPI(title="document-model-eval-lab")
STATIC = Path(__file__).parent / "static"
_curve: list[dict] = []


class Experiment(BaseModel):
    n_labels: int = Field(64, ge=8, le=512)
    seed: int = Field(0, ge=0, le=50)


class Classify(BaseModel):
    text: str = Field(min_length=3, max_length=4000)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/meta")
def meta():
    return {"classes": CLASSES, "gates": GATES, "champion": ex.CHAMPION, "registry": ex.REGISTRY}


@app.post("/api/experiment")
def experiment(req: Experiment):
    return ex.run(req.n_labels, req.seed)


@app.get("/api/learning-curve")
def learning_curve():
    if not _curve:
        _curve.extend(ex.learning_curve())
    return _curve


@app.get("/api/sample")
def sample(label: str | None = None, scanned: bool = False, seed: int | None = None):
    rng = random.Random(seed if seed is not None else random.randrange(10**6))
    lab = label or rng.choice(CLASSES)
    if lab not in CLASSES:
        raise HTTPException(404, "unknown document type")
    return {"label": lab, "scanned": scanned, "text": make_doc(lab, rng, True, scanned)}


@app.post("/api/classify")
def classify(req: Classify):
    if "model" not in ex.LAST:
        ex.run(64, 0)
    p = ex.LAST["model"].predict_proba(featurize([req.text]))[0]
    top = np.argsort(-p)[:3]
    conf = float(p[top[0]])
    return {
        "model": ex.LAST["name"],
        "top": [{"type": CLASSES[i], "confidence": round(float(p[i]), 3)} for i in top],
        "decision": "auto-accept" if conf >= ex.LAST["threshold"] else "human review",
        "threshold": ex.LAST["threshold"],
    }
