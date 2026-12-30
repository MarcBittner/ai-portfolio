from pathlib import Path

from fastapi import Depends, FastAPI, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import core
from .corpus import QUESTIONS, SECTIONS

app = FastAPI(title="Procedure answer bench")
STATIC = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=STATIC), name="static")


def config(search: str = Query("hybrid", pattern="^(words|hybrid)$"), current_only: bool = True, rerank: bool = True,
           guard: bool = True, threshold: float = Query(0.3, ge=0, le=1)):
    return {"search": search, "current_only": current_only, "rerank": rerank, "guard": guard, "threshold": threshold}


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/start")
def start():
    return {"release": core.RELEASE, "baseline": core.BASELINE, "sections": SECTIONS,
            "examples": [QUESTIONS[i][0] for i in (3, 9, 0, 12, 14)]}


@app.get("/api/ask")
def ask(q: str = Query(min_length=1, max_length=300), cfg: dict = Depends(config)):  # noqa: B008
    return core.answer(q, cfg)


@app.get("/api/score")
def scores(cfg: dict = Depends(config)):  # noqa: B008
    return {**core.score(cfg), "gate": core.gate(cfg, core.RELEASE)}
