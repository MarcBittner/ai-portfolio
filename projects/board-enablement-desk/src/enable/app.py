from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import core

WEB = Path(__file__).resolve().parents[2] / "web"

app = FastAPI(title="Board enablement desk")


class Check(BaseModel):
    board: str
    release: str
    probe: str = Field(max_length=8000)
    applied: list[str] = []
    deferred: list[str] = []
    lab: bool = False


@app.get("/health")
def health() -> dict:
    core.matcher()
    return {"status": "ok"}


@app.get("/api/catalog")
def catalog() -> dict:
    return {
        "boards": [{"id": k, "label": v["label"], "partner": v["partner"],
                    "probe": "".join(d["modalias"] + "\n" for d in v["devices"])} for k, v in core.BOARDS.items()],
        "releases": [{"id": k, "label": v["label"]} for k, v in core.RELEASES.items()],
    }


@app.post("/api/check")
def check(req: Check) -> dict:
    if req.board not in core.BOARDS or req.release not in core.RELEASES:
        raise HTTPException(422, "Unknown board or release")
    if len(core.parse_probe(req.probe)) > 40:
        raise HTTPException(422, "Paste at most 40 devices")
    return core.assess(req.board, req.release, req.probe, set(req.applied), set(req.deferred), req.lab)


@app.get("/")
def index() -> FileResponse:
    return FileResponse(WEB / "index.html")
