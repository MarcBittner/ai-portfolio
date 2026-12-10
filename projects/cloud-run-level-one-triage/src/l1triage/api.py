from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse

from . import evaluate
from .sim import SCENARIOS
from .summary import summarise
from .triage import triage

app = FastAPI(title="Cloud Run level-one triage")
STATIC = Path(__file__).parent / "static"


def _known(key: str) -> str:
    if key not in SCENARIOS:
        raise HTTPException(404, "unknown alert")
    return key


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/alerts")
def alerts():
    return [{"key": s.key, "title": s.title, "alert": s.alert} for s in SCENARIOS.values()]


@app.get("/api/triage/{key}")
def get_triage(key: str):
    return triage(_known(key))


@app.post("/api/summary/{key}")
def post_summary(key: str, request: Request):
    return summarise(triage(_known(key)), visitor=request.headers.get("x-forwarded-for", "")[:64])


@app.get("/api/eval")
def get_eval():
    return evaluate.run()
