from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import cutover, shadow, standards

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Write-path cutover and rule-to-model shadow")


class Cut(BaseModel):
    inject_bug: bool = False


class Shadow(BaseModel):
    fuel_shift: float = 0.0


class Manifest(BaseModel):
    manifest: dict[str, bool]


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.post("/api/cutover")
def do_cutover(body: Cut) -> dict:
    return cutover.simulate(body.inject_bug)


@app.post("/api/shadow")
def do_shadow(body: Shadow) -> dict:
    if not -1.0 <= body.fuel_shift <= 3.0:
        raise HTTPException(422, "fuel_shift out of range")
    return shadow.run(body.fuel_shift)


@app.get("/api/standards")
def get_standards() -> dict:
    return {"required": standards.REQUIRED, "squads": standards.all_squads()}


@app.post("/api/standards/check")
def check_standards(body: Manifest) -> dict:
    return standards.check(body.manifest)
