from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .drill import DrillError, run
from .releases import RELEASES

app = FastAPI(title="release-recovery-drill")
STATIC = Path(__file__).parent / "static"


class Drill(BaseModel):
    release: str = Field(max_length=60)
    actions: list[str] = Field(default=[], max_length=20)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/releases")
def releases() -> list[dict]:
    return [{"id": r.id, "title": r.title, "summary": r.summary} for r in RELEASES.values()]


@app.post("/api/drill")
def drill(body: Drill) -> dict:
    try:
        return run(body.release, body.actions)
    except DrillError as exc:
        raise HTTPException(409, str(exc)) from exc


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
