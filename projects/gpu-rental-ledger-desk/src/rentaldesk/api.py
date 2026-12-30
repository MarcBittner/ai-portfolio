from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import core

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="GPU rental ledger desk", docs_url=None, redoc_url=None, openapi_url=None)


class Replay(BaseModel):
    actions: list[dict[str, str | int | bool]] = Field(default_factory=list, max_length=150)


@app.get("/health")
def health():
    return {"ok": True}


@app.post("/api/replay")
def replay(body: Replay):
    try:
        return core.replay(body.actions)
    except core.Refused as e:
        raise HTTPException(422, f"actions: {e}") from e


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
