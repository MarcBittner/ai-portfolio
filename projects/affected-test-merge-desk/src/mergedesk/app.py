import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import engine

WEB = Path(os.environ.get("WEB_DIR", Path(__file__).resolve().parents[2] / "web"))
app = FastAPI(title="Affected test merge desk")


class Change(BaseModel):
    files: list[str] = Field(default_factory=list, max_length=20)
    author: str = Field("engineer", pattern="^(engineer|agent)$")
    shards: int = Field(4, ge=1, le=8)
    select: bool = True
    cache: bool = True
    asks: list[str] = Field(default_factory=list, max_length=5)


@app.get("/")
def index():
    return FileResponse(WEB / "index.html")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/repo")
def repo():
    return {"files": [{"path": p, "label": v[1]} for p, v in engine.FILES.items()],
            "asks": [{"id": k, "label": v[0]} for k, v in engine.ASKS.items()]}


@app.post("/api/plan")
def plan(change: Change):
    try:
        return engine.plan(change.files, change.author, change.shards, change.select, change.cache, change.asks)
    except ValueError as e:
        raise HTTPException(422, str(e))
