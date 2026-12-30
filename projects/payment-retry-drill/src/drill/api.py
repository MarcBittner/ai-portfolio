from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import drills
from .sale import SAFEGUARDS

app = FastAPI(title="Payment retry drill")
PAGE = Path(__file__).parent / "static" / "index.html"


class Change(BaseModel):
    safeguards: list[str] = Field(max_length=20)


@app.get("/")
def page() -> FileResponse:
    return FileResponse(PAGE)


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/api/safeguards")
def safeguards() -> list[dict]:
    return [{"id": k, "label": v} for k, v in SAFEGUARDS.items()]


@app.post("/api/drill")
def drill(change: Change) -> dict:
    try:
        return drills.run(set(change.safeguards))
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
