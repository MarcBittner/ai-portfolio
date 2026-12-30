from pathlib import Path
from typing import Literal

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .report import diagnose, themes
from .rules import PLACES
from .samples import SAMPLES

app = FastAPI(title="Luau Bug Desk", docs_url=None, redoc_url=None, openapi_url=None)


class Report(BaseModel):
    said: str = Field("", max_length=600)
    script: str = Field(min_length=1, max_length=12000)
    place: Literal["server", "client", "gui", "module"] = "server"
    log: str = Field("", max_length=4000)


@app.get("/")
def page() -> FileResponse:
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/api/samples")
def samples() -> dict:
    return {"samples": SAMPLES, "places": PLACES, "themes": themes(SAMPLES)}


@app.post("/api/diagnose")
def run(r: Report) -> dict:
    return diagnose(r.said, r.script, r.place, r.log)
